from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import formats, timezone
from django.utils.html import format_html, format_html_join
from unfold.admin import ModelAdmin

from games.models import AdventDay, PlayerSeason

from .models import ManualBonus, Submission, Trophy, TrophyAward
from .queries import with_correction_points
from .services import eligible_trophies, grade_submission, grant_bonus, grant_trophy, revoke_trophy


class CorrectionStatusFilter(admin.SimpleListFilter):
    title = "État de correction"
    parameter_name = "correction"

    def lookups(self, request, model_admin):
        return (("pending", "En attente"), ("graded", "Corrigée"))

    def queryset(self, request, queryset):
        if self.value() in ("pending", "graded"):
            return queryset.filter(correction_points__isnull=self.value() == "pending")
        return queryset


class CorrectionForm(forms.ModelForm):
    trophies = forms.ModelMultipleChoiceField(queryset=Trophy.objects.none(), required=False, label="Trophées à attribuer", widget=forms.CheckboxSelectMultiple)
    points = forms.IntegerField(min_value=0, label="Points de base (score et solde)")
    final_points = forms.IntegerField(min_value=0, max_value=2147483647, required=False, label="Points finaux (score uniquement)", help_text="Vide : calcul automatique avec le multiplicateur.")
    comment = forms.CharField(
        required=False, max_length=2000, label="Commentaire au joueur",
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Visible immédiatement par le joueur. La solution reste dans la fiche de l’énigme.",
    )

    class Meta:
        model = Submission
        fields = ()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk or "points" not in self.fields:
            return
        self.fields["points"].max_value = self.instance.day.points
        self.fields["points"].help_text = f"Maximum ordinaire : {self.instance.day.points} points."
        if "trophies" in self.fields:
            self.fields["trophies"].queryset = eligible_trophies(self.instance.participation)
        from shop.models import PuzzleUse, ShopItem
        multiplier = 2 if PuzzleUse.objects.filter(participation=self.instance.participation, day=self.instance.day, kind=ShopItem.Kind.DOUBLE).exists() else 1
        self.fields["final_points"].help_text = f"Multiplicateur ×{multiplier}. Vide : calcul automatique. Un montant saisi remplace le résultat calculé."
        correction = self.instance.corrections.first()
        if correction:
            base = correction.base_points if correction.base_points is not None else correction.points
            self.initial.update(points=base, final_points=correction.points if correction.points != base * multiplier else None, comment=correction.comment)

    def clean_points(self):
        points = self.cleaned_data["points"]
        if points > self.instance.day.points:
            raise forms.ValidationError(f"Le maximum est de {self.instance.day.points} points.")
        return points


@admin.register(Submission)
class SubmissionAdmin(ModelAdmin):
    form = CorrectionForm
    list_display = ("day", "participation", "attempt_number", "submitted_at", "awarded_points")
    list_filter = ("day__calendar", "day", "participation__user", CorrectionStatusFilter)
    list_select_related = ("day", "day__calendar", "participation", "participation__user")
    search_fields = ("participation__user__nickname", "day__title")
    readonly_fields = (
        "day", "participation", "attempt_number", "submitted_at", "submitted_answer",
        "expected_solution", "private_notes", "correction_history",
    )
    actions = None

    def get_queryset(self, request):
        return with_correction_points(super().get_queryset(request))

    def get_fields(self, request, obj=None):
        if obj and self.has_change_permission(request, obj):
            return (*self.readonly_fields[:-1], "points", "final_points", "comment", *(("trophies",) if request.user.has_perm("scoring.add_trophyaward") else ()), "correction_history")
        return self.readonly_fields

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return (
            (obj is None or not obj.day.calendar.is_finalized)
            and super().has_change_permission(request, obj)
        )

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        try:
            return super().changeform_view(request, object_id, form_url, extra_context)
        except ValidationError as error:
            self.message_user(request, " ".join(error.messages), level=messages.ERROR)
            return redirect(request.path)

    @transaction.atomic
    def save_model(self, request, obj, form, change):
        grade_submission(
            submission=obj,
            points=form.cleaned_data["points"],
            final_points=form.cleaned_data.get("final_points"),
            comment=form.cleaned_data["comment"],
            grader=request.user,
        )
        for trophy in form.cleaned_data.get("trophies", ()):
            grant_trophy(trophy=trophy, participation=obj.participation, submission=obj, grader=request.user)

    @admin.display(description="Points", ordering="correction_points")
    def awarded_points(self, obj):
        return "En attente" if obj.correction_points is None else obj.correction_points

    @admin.display(description="Réponse du joueur")
    def submitted_answer(self, obj):
        return obj.answer_text or self._lines(choice["text"] for choice in obj.selected_choices)

    @admin.display(description="Solution attendue")
    def expected_solution(self, obj):
        day = obj.day
        if day.question_type == AdventDay.QuestionType.TEXT:
            return day.expected_answer
        return self._lines(day.choices.filter(is_correct=True).values_list("text", flat=True))

    @admin.display(description="Notes privées")
    def private_notes(self, obj):
        return obj.day.grading_notes

    @admin.display(description="Historique des corrections")
    def correction_history(self, obj):
        history = format_html_join(
            "", "<li>{} · {} · {} point(s) {}</li>",
            (
                (
                    formats.date_format(timezone.localtime(item.corrected_at), "SHORT_DATETIME_FORMAT"),
                    item.corrected_by.nickname,
                    item.points,
                    item.comment,
                )
                for item in obj.corrections.select_related("corrected_by")
            ),
        )
        return format_html("<ul>{}</ul>", history) if history else "En attente de correction"

    @staticmethod
    def _lines(values):
        return format_html_join("", "<div>{}</div>", ((value,) for value in values))


class BonusForm(forms.ModelForm):
    def clean_participation(self):
        participation = self.cleaned_data["participation"]
        if participation.calendar.is_finalized:
            raise forms.ValidationError("Cette édition est clôturée définitivement.")
        return participation


@admin.register(ManualBonus)
class ManualBonusAdmin(ModelAdmin):
    form = BonusForm
    list_display = ("participation", "points", "reason", "granted_by", "granted_at")
    list_filter = ("participation__calendar", "participation__user")
    list_select_related = ("participation", "participation__calendar", "participation__user", "granted_by")
    search_fields = ("participation__user__nickname", "reason")
    fields = ("participation", "points", "reason", "granted_by", "granted_at")
    readonly_fields = ("granted_by", "granted_at")
    actions = None

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        grant_bonus(bonus=obj, grader=request.user)


class TrophyForm(forms.ModelForm):
    allow_finalized = False
    class Meta:
        model = Trophy
        fields = "__all__"
        labels = {
            "calendar": "Édition", "name": "Nom", "description": "Condition d’obtention",
            "points": "Points bonus", "single_winner": "Un seul gagnant",
            "is_secret": "Condition secrète", "is_published": "Publié",
            "is_active": "Actif", "starts_at": "Disponible à partir du",
            "ends_at": "Disponible jusqu’au", "position": "Ordre d’affichage",
            "illustration": "Identifiant de l’illustration",
        }

    def clean(self):
        cleaned = super().clean()
        calendar = cleaned.get("calendar")
        if calendar and calendar.is_finalized and not self.allow_finalized:
            self.add_error("calendar", "Cette édition est clôturée définitivement.")
        start, end = cleaned.get("starts_at"), cleaned.get("ends_at")
        if start and end and start >= end:
            self.add_error("ends_at", "La fin doit être postérieure au début.")
        return cleaned


@admin.register(Trophy)
class TrophyAdmin(ModelAdmin):
    form = TrophyForm
    list_display = ("name", "calendar", "points", "single_winner", "is_secret", "is_published", "is_active", "active_awards")
    list_filter = ("calendar", "is_published", "is_active", "single_winner", "is_secret")
    list_select_related = ("calendar",)
    search_fields = ("name",)
    actions = None
    fieldsets = (
        ("Identité", {"fields": ("calendar", "name", "description", "illustration", "position")}),
        ("Récompense", {"fields": ("points", "single_winner", "is_secret")}),
        ("Disponibilité", {"fields": ("is_published", "is_active", "starts_at", "ends_at")}),
    )

    def get_queryset(self, request):
        from django.db.models import Count, Q
        return super().get_queryset(request).annotate(
            active_award_count=Count("awards", filter=Q(awards__revoked_at__isnull=True))
        )

    @admin.display(description="Attribués", ordering="active_award_count")
    def active_awards(self, obj):
        return obj.active_award_count

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.pk:
            return ("calendar", "single_winner") if obj.awards.exists() else ("calendar",)
        return ()

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        form.allow_finalized = request.user.is_superuser
        return form

    def has_change_permission(self, request, obj=None):
        return (request.user.is_superuser or obj is None or not obj.calendar.is_finalized) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_delete_permission(request, obj)


class TrophyAwardForm(forms.ModelForm):
    class Meta:
        model = TrophyAward
        fields = ("trophy", "participation")

    def clean(self):
        data = super().clean()
        trophy, participation = data.get("trophy"), data.get("participation")
        if trophy and participation and (participation.calendar.is_finalized or not participation.is_active or not eligible_trophies(participation).filter(pk=trophy.pk).exists()):
            raise forms.ValidationError("Ce trophée ne peut pas être attribué à ce joueur.")
        return data


class TrophyRevocationForm(forms.ModelForm):
    revocation_reason = forms.CharField(max_length=250, label="Motif obligatoire de l’annulation")

    class Meta:
        model = TrophyAward
        fields = ("revocation_reason",)


@admin.register(TrophyAward)
class TrophyAwardAdmin(ModelAdmin):
    list_display = ("trophy", "participation", "points", "granted_at", "granted_by", "is_revoked")
    list_filter = ("trophy__calendar", "trophy", "revoked_at")
    list_select_related = ("trophy", "participation__user", "participation__calendar", "granted_by")
    search_fields = ("trophy__name", "participation__user__nickname")
    fields = ("trophy", "participation", "submission", "points", "single_winner", "granted_by", "granted_at", "revoked_by", "revoked_at", "revocation_reason")
    readonly_fields = fields
    actions = None

    @admin.display(description="Annulé", boolean=True)
    def is_revoked(self, obj):
        return obj.revoked_at is not None

    def get_form(self, request, obj=None, **kwargs):
        kwargs["form"] = TrophyAwardForm if obj is None else TrophyRevocationForm
        return super().get_form(request, obj, **kwargs)

    def get_fields(self, request, obj=None):
        return ("trophy", "participation") if obj is None else self.fields

    def get_readonly_fields(self, request, obj=None):
        if obj is None:
            return ()
        if self.has_change_permission(request, obj):
            return tuple(field for field in self.fields if field != "revocation_reason")
        return self.fields

    def has_change_permission(self, request, obj=None):
        return (obj is None or (not obj.revoked_at and not obj.participation.calendar.is_finalized)) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_delete_permission(request, obj)

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        try:
            return super().changeform_view(request, object_id, form_url, extra_context)
        except ValidationError as error:
            self.message_user(request, " ".join(error.messages), level=messages.ERROR)
            return redirect(request.path)

    def save_model(self, request, obj, form, change):
        if change:
            saved = revoke_trophy(award=obj, grader=request.user, reason=form.cleaned_data["revocation_reason"])
        else:
            saved = grant_trophy(trophy=obj.trophy, participation=obj.participation, grader=request.user)
        obj.__dict__.update(saved.__dict__)
