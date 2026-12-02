from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Exists, OuterRef
from django.http import Http404
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.decorators import method_decorator
from django.utils.html import format_html
from django.views.decorators.http import require_POST, require_safe

from scoring.forms import ParticipantBonusForm
from scoring.models import AnswerCorrection, ManualBonus, Submission, TrophyAward
from scoring.queries import with_response_counts, with_scores
from scoring.services import grant_bonus

from .forms import AnswerChoiceInlineFormSet
from .figure_visibility_admin import visibility_page
from .design.generator import generate_calendar_design
from .layout import generate_calendar_layout
from unfold.admin import ModelAdmin, TabularInline
from .models import (
    AdventCalendar,
    AdventDay,
    PlayerSeason,
    AnswerChoice,
)

# ==========================================
# APERÇU DES ÉNIGMES
# ==========================================


class AdventDayInline(TabularInline):

    model = AdventDay

    extra = 0

    max_num = 24

    fields = (
        "day_number",
        "title",
        "starts_at",
        "ends_at",
        "points",
        "is_published",
        "is_neutralized",
    )

    readonly_fields = fields

    show_change_link = True

    can_delete = False

    ordering = ("day_number",)

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# ==========================================
# ÉDITIONS
# ==========================================

@admin.register(AdventCalendar)
class AdventCalendarAdmin(ModelAdmin):

    warn_unsaved_form = True

    list_fullwidth = True

    list_filter_submit = True

    list_per_page = 30
    change_form_template = "admin/games/adventcalendar/change_form.html"
    list_display = (
        "year",
        "title",
        "starts_at",
        "ends_at",
        "status",
        "player_count",
        "day_count",
        "registration_enabled",
        "management_link",
    )

    list_filter = (
        "is_published",
        "is_finalized",
        "registration_enabled",
    )

    search_fields = (
        "title",
        "=year",
    )

    ordering = ("-year",)

    inlines = [AdventDayInline]

    readonly_fields = (
        "created_at",
        "status",
        "player_count",
        "day_count",
        "pending_corrections",
    )

    fieldsets = (
        (
            "Informations générales",
            {
                "fields": (
                    "year",
                    "title",
                    "description",
                )
            },
        ),
        (
            "Période de jeu",
            {
                "fields": (
                    "starts_at",
                    "ends_at",
                )
            },
        ),
        (
            "Publication et inscriptions",
            {
                "fields": (
                    "is_published",
                    "layout_seed",
                    "registration_enabled",
                    "pending_corrections",
                    "is_finalized",
                )
            },
        ),
        (
            "Statistiques",
            {
                "fields": (
                    "status",
                    "player_count",
                    "day_count",
                    "created_at",
                )
            },
        ),
    )

    @admin.display(description="Joueurs")
    def player_count(self, obj):
        if not obj.pk:
            return 0

        return obj.players.filter(
            is_active=True
        ).count()

    @admin.display(description="Cases")
    def day_count(self, obj):
        if not obj.pk:
            return "0/24"

        return f"{obj.days.count()}/24"

    @admin.display(description="Réponses en attente de correction")
    def pending_corrections(self, obj):
        if not obj.pk:
            return 0
        remaining = Submission.objects.filter(
            day__calendar=obj, day__is_neutralized=False,
        ).filter(~Exists(AnswerCorrection.objects.filter(submission_id=OuterRef("pk")))).count()
        if remaining:
            return f"{remaining} réponse(s) en attente. La clôture définitive bloque toute correction."
        return 0

    def get_urls(self):
        return [
            path("lutins/", self.admin_site.admin_view(self.figure_visibility), name="games_adventcalendar_figure_visibility"),
            path(
                "<int:object_id>/board/",
                self.admin_site.admin_view(self.management_board),
                name="games_adventcalendar_board",
            ),
            *super().get_urls(),
        ]

    def figure_visibility(self, request):
        return visibility_page(request, self.admin_site)

    @admin.display(description="Calendrier")
    def management_link(self, obj):
        return format_html(
            '<a class="underline" href="{}">Ouvrir le calendrier de gestion</a>',
            reverse("admin:games_adventcalendar_board", args=[obj.pk]),
        )

    @method_decorator(require_safe)
    def management_board(self, request, object_id):
        calendar = self.get_object(request, object_id)
        if calendar is None:
            raise Http404
        if not self.has_view_or_change_permission(request, calendar):
            raise PermissionDenied

        design = calendar.board_design
        if design is None:
            seed = calendar.layout_seed if calendar.layout_seed is not None else calendar.year
            design = generate_calendar_design(generate_calendar_layout(seed=seed))
        days = {day.day_number: day for day in calendar.days.all()}
        day_admin = self.admin_site.get_model_admin(AdventDay)
        cells = []
        for face in design["cells"]:
            day = days.get(face["day_number"])
            if day and day.is_neutralized:
                state, label, badge = "neutralized", "Journée neutralisée", "–"
            elif day and day.can_view_solution:
                state, label, badge = "closed", "Terminée", "✓"
            elif day and day.is_available:
                state, label, badge = "open", "Ouverte", "→"
            elif day and day.is_published:
                state, label, badge = "published", "Publiée", "P"
            elif day and day.is_configured:
                state, label, badge = "draft", "Brouillon", "B"
            else:
                state, label, badge = "unconfigured", "Non configurée", "·"
            url = ""
            if day and day_admin.has_view_or_change_permission(request, day):
                url = reverse("admin:games_adventday_change", args=[day.pk])
            cells.append({
                **face, "url": url, "state": state,
                "state_label": label, "management_badge": badge,
            })

        playable = [day for day in days.values() if not day.is_neutralized]
        return TemplateResponse(request, "admin/games/adventcalendar/management_board.html", {
            **self.admin_site.each_context(request),
            "title": f"Calendrier de gestion · {calendar.year}",
            "calendar": calendar,
            "cells": cells,
            "can_edit_days": not calendar.is_finalized and day_admin.has_change_permission(request),
            "neutralized_count": len(days) - len(playable),
            "playable_count": len(playable),
            "configured_count": sum(day.is_configured for day in playable),
        })

    def save_model(self, request, obj, form, change):

        super().save_model(
            request,
            obj,
            form,
            change,
        )

        if not change:

            AdventDay.objects.bulk_create([
                AdventDay(
                    calendar=obj,
                    day_number=day,
                )
                for day in range(1, 25)
            ])

    def get_readonly_fields(self, request, obj=None):
        if obj:
            fields = (*self.readonly_fields, "year")
            if obj.board_design is not None:
                return (*fields, "layout_seed")
            return fields

        return self.readonly_fields

    def has_change_permission(self, request, obj=None):
        if obj and obj.is_finalized:
            return False

        return super().has_change_permission(
            request, obj
        )

    def has_delete_permission(self, request, obj=None):
        return False


# ==========================================
# ÉNIGMES
# ==========================================

class AnswerChoiceInline(TabularInline):

    model = AnswerChoice

    formset = AnswerChoiceInlineFormSet

    extra = 0

    fields = (
        "position",
        "text",
        "is_correct",
    )

    ordering = ("position", "pk")

    verbose_name = "Proposition"

    verbose_name_plural = "Propositions de réponse"

    def has_add_permission(self, request, obj=None):

        if obj and obj.calendar.is_finalized:
            return False

        return super().has_add_permission(request, obj)

    def has_change_permission(self, request, obj=None):

        if obj and obj.calendar.is_finalized:
            return False

        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):

        if obj and obj.calendar.is_finalized:
            return False

        return super().has_delete_permission(request, obj)

@admin.register(AdventDay)

class AdventDayAdmin(ModelAdmin):

    warn_unsaved_form = True
    list_fullwidth = True
    list_filter_submit = True
    list_per_page = 30
    change_form_template = "admin/games/adventday/change_form.html"
    inlines = [AnswerChoiceInline]
    list_display = (
        "calendar",
        "day_number",
        "title",
        "question_type",
        "starts_at",
        "ends_at",
        "points",
        "status",
        "solution_status",
    )

    list_filter = (
        "calendar",
        "question_type",
        "is_published",
        "is_neutralized",
    )

    search_fields = (
        "title",
        "description",
    )

    ordering = (
        "-calendar__year",
        "day_number",
    )

    readonly_fields = (
        "calendar",
        "day_number",
        "status",
        "created_at",
        "updated_at",
    )

    
    fieldsets = (
        (
            "Calendrier",
            {
                "fields": (
                    "calendar",
                    "day_number",
                    "is_neutralized",
                )
            },
        ),
        (
            "Contenu de l'énigme",
            {
                "fields": (
                    "title",
                    "description",
                    "image",
                    "question_type",
                )
            },
        ),
        (
            "Solution de l'énigme",
            {
                "fields": (
                    "expected_answer",
                    "answer_explanation",
                ),
                "description": (
                    "Ces informations seront dévoilées "
                    "aux participants après la fermeture "
                    "de l'énigme."
                ),
            },
        ),
        (
            "Notes privées de correction",
            {
                "fields": (
                    "grading_notes",
                ),
                "description": (
                    "Informations strictement réservées "
                    "aux administrateurs."
                ),
                "classes": ("collapse",),
            },
        ),
        (
            "Disponibilité",
            {
                "fields": (
                    "starts_at",
                    "ends_at",
                    "is_published",
                    "status",
                )
            },
        ),
        (
            "Règles du jeu",
            {
                "fields": (
                    "points",
                ),
                "description": (
                    "Une tentative gratuite par joueur. "
                    "Les tentatives supplémentaires "
                    "nécessitent un objet de la boutique."
                ),
            },
        ),
        (
            "Informations",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )


    def has_add_permission(self, request):
        return False

    def _board_url(self, request, day):
        calendar_admin = self.admin_site.get_model_admin(AdventCalendar)
        if calendar_admin.has_view_or_change_permission(request, day.calendar):
            return reverse("admin:games_adventcalendar_board", args=[day.calendar_id])
        return ""

    def render_change_form(self, request, context, add=False, change=False, form_url="", obj=None):
        if obj is not None and not context.get("is_popup"):
            context["management_board_url"] = self._board_url(request, obj)
        return super().render_change_form(request, context, add, change, form_url, obj)

    def response_post_save_change(self, request, obj):
        if "_save_and_return_to_board" in request.POST:
            board_url = self._board_url(request, obj)
            if board_url:
                return redirect(board_url)
        return super().response_post_save_change(request, obj)

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        if obj and obj.calendar.is_finalized:
            return False

        return super().has_change_permission(
            request, obj
        )
    @admin.display(
        boolean=True,
        description="Solution dévoilée",
    )
    def solution_status(self, obj):

        return obj.can_view_solution

# ==========================================
# PARTICIPATIONS
# ==========================================

@admin.register(PlayerSeason)
class PlayerSeasonAdmin(ModelAdmin):

    warn_unsaved_form = True

    list_fullwidth = True

    list_filter_submit = True

    list_per_page = 30
    change_form_template = "admin/games/playerseason/change_form.html"
    list_display = (
        "nickname",
        "email",
        "calendar",
        "joined_at",
        "is_active",
        "score",
        "balance",
        "response_count",
        "pending_count",
    )

    list_filter = (
        "calendar",
        "is_active",
    )

    search_fields = (
        "user__nickname",
        "user__email",
    )

    ordering = (
        "-calendar__year",
        "user__nickname",
    )

    readonly_fields = (
        "user",
        "email",
        "calendar",
        "joined_at",
    )

    def get_queryset(self, request):
        participations = (
            super().get_queryset(request).select_related("user", "calendar")
            .defer("calendar__board_design")
        )
        return with_scores(with_response_counts(participations))

    @admin.display(description="Pseudo", ordering="user__nickname")
    def nickname(self, obj):
        return obj.user.nickname

    @admin.display(description="Adresse email", ordering="user__email")
    def email(self, obj):
        return obj.user.email

    @admin.display(description="Score", ordering="score")
    def score(self, obj):
        return obj.score

    @admin.display(description="Solde", ordering="balance")
    def balance(self, obj):
        return obj.balance

    @admin.display(description="Réponses envoyées", ordering="response_count")
    def response_count(self, obj):
        return obj.response_count

    @admin.display(description="En attente", ordering="pending_count")
    def pending_count(self, obj):
        return obj.pending_count

    def get_urls(self):
        return [
            path(
                "<int:object_id>/bonus/",
                self.admin_site.admin_view(self.add_participant_bonus),
                name="games_playerseason_bonus",
            ),
            *super().get_urls(),
        ]

    def render_change_form(self, request, context, add=False, change=False, form_url="", obj=None):
        if obj is not None:
            context.update(response_history=None, bonus_history=None)
            response_admin = self.admin_site.get_model_admin(Submission)
            bonus_admin = self.admin_site.get_model_admin(ManualBonus)
            if response_admin.has_view_or_change_permission(request):
                submissions = (
                    obj.submissions.filter(day__is_neutralized=False)
                    .select_related("day__calendar").defer("day__calendar__board_design")
                    .prefetch_related("corrections").order_by("day__day_number", "attempt_number")
                )
                context["response_history"] = [
                    {"submission": item, "correction": item.corrections.first(),
                     "can_correct": response_admin.has_change_permission(request, item)}
                    for item in submissions
                    if response_admin.has_view_or_change_permission(request, item)
                ]
            if bonus_admin.has_view_permission(request):
                context["bonus_history"] = obj.manual_bonuses.select_related("granted_by")
            if not obj.calendar.is_finalized and bonus_admin.has_add_permission(request):
                context["participant_bonus_form"] = ParticipantBonusForm()
            if request.user.has_perm("scoring.view_trophyaward") or request.user.has_perm("scoring.change_trophyaward"):
                context["trophy_history"] = obj.trophy_awards.select_related("trophy", "granted_by")
            context["can_grant_trophy"] = not obj.calendar.is_finalized and obj.is_active and request.user.has_perm("scoring.add_trophyaward")
            context["playable_count"] = obj.calendar.days.playable().count()
        return super().render_change_form(request, context, add, change, form_url, obj)

    @method_decorator(require_POST)
    def add_participant_bonus(self, request, object_id):
        participation = self.get_object(request, object_id)
        if participation is None:
            raise Http404
        bonus_admin = self.admin_site.get_model_admin(ManualBonus)
        if (
            not self.has_view_or_change_permission(request, participation)
            or not bonus_admin.has_add_permission(request)
            or participation.calendar.is_finalized
        ):
            raise PermissionDenied
        form = ParticipantBonusForm(request.POST)
        if form.is_valid():
            bonus = form.save(commit=False)
            bonus.participation = participation
            try:
                grant_bonus(bonus=bonus, grader=request.user)
            except ValidationError as error:
                self.message_user(request, " ".join(error.messages), level=messages.ERROR)
            else:
                self.message_user(request, "Bonus attribué.", level=messages.SUCCESS)
        else:
            self.message_user(
                request,
                " ".join(message for errors in form.errors.values() for message in errors),
                level=messages.ERROR,
            )
        return redirect("admin:games_playerseason_change", object_id)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        if obj and obj.calendar.is_finalized:
            return False

        return super().has_change_permission(
            request, obj
        )
