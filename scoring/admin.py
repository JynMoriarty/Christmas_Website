from django import forms
from django.contrib import admin
from django.utils import formats, timezone
from django.utils.html import format_html, format_html_join
from unfold.admin import ModelAdmin

from games.models import AdventDay

from .models import ManualBonus, Submission
from .queries import with_correction_points
from .services import grade_submission, grant_bonus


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
    points = forms.IntegerField(min_value=0, label="Points attribués")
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
        correction = self.instance.corrections.first()
        if correction:
            self.initial.update(points=correction.points, comment=correction.comment)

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
            return (*self.readonly_fields[:-1], "points", "comment", "correction_history")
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

    def save_model(self, request, obj, form, change):
        grade_submission(
            submission=obj,
            points=form.cleaned_data["points"],
            comment=form.cleaned_data["comment"],
            grader=request.user,
        )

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
