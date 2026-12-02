import secrets
from mimetypes import guess_type

from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.admin.views.decorators import (
    staff_member_required,
)
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from scoring.forms import PlayerAnswerForm
from scoring.models import FIRST_ATTEMPT, Submission, Trophy, TrophyAward
from django.utils import timezone
from scoring.queries import latest_attempts, with_correction_points, with_scores
from shop.services import puzzle_options, use_puzzle_bonus
from scoring.services import submit_answer

from .layout import generate_calendar_layout
from .figure_visibility import figures_are_visible
from .models import AdventCalendar, AdventDay, PlayerSeason

from .design.generator import (
    generate_calendar_design,
)

ANSWER_CONFIRMATION_SALT = "scoring.answer-confirmation"


@staff_member_required
def calendar_preview(request):

    seed = request.GET.get("seed", "2026")

    try:

        seed = int(seed)

        if not 0 <= seed <= 4294967295:
            seed = 2026

    except (ValueError, TypeError):

        seed = 2026

    layout = generate_calendar_layout(
        seed=seed
    )

    design = generate_calendar_design(
        layout
    )

    context = {
        "layout": layout,
        "design": design,

        "cells": design["cells"],

        "seed": seed,
        "next_seed": secrets.randbits(32),

        "year": 2026,
        "is_preview": True,
    }

    return render(
        request,
        "games/calendar.html",
        context,
    )


@never_cache
@login_required
@require_POST
def join_edition(request, year):
    with transaction.atomic():
        calendar = get_object_or_404(
            AdventCalendar.objects.select_for_update().defer("board_design"),
            year=year,
            is_published=True,
        )
        members = PlayerSeason.objects.filter(calendar=calendar, user=request.user)
        member = members.first()
        if member:
            if not member.is_active:
                raise PermissionDenied("Cette participation est désactivée.")
        else:
            if not calendar.can_join:
                raise PermissionDenied("Les inscriptions à cette édition sont fermées.")
            members.get_or_create(calendar=calendar, user=request.user)

    return redirect("games:player_calendar", year=year)


def _player_days(user):
    return (
        AdventDay.objects.select_related("calendar")
        .defer("calendar__board_design", "grading_notes")
        .filter(
            is_neutralized=False,
            calendar__is_published=True,
            calendar__players__user=user,
            calendar__players__is_active=True,
        )
    )


def _player_cell(cell, day, year, submissions):
    url = ""
    if day and day.is_neutralized:
        state, label = "neutralized", "Journée neutralisée"
    elif day is None or not day.is_published:
        state, label = "unpublished", "Non publiée"
    elif day.is_available:
        state, label = "open", "Ouverte"
        url = reverse("games:day_detail", args=[year, day.day_number])
    elif day.can_view_solution:
        state, label = "closed", "Solution"
        url = reverse("games:day_detail", args=[year, day.day_number]) + "#solution"
    else:
        state, label = "locked", "À venir"
    cell = {**cell, "state": state, "state_label": label, "url": url}
    if url and day is not None:
        cell["puzzle_title"] = day.title
    if day is not None and day.pk in submissions:
        graded = submissions[day.pk] is not None
        cell["answer_state"] = "graded" if graded else "pending"
        cell["answer_label"] = "Réponse corrigée" if graded else "Réponse envoyée, correction en attente"
    elif state == "open":
        cell["answer_label"] = "Sans réponse"
    return cell


def _player_submissions(user, *, year):
    return latest_attempts(Submission.objects.filter(
        participation__user=user,
        participation__calendar__year=year,
        participation__is_active=True,
        day__is_neutralized=False,
    ))


def _player_calendar_for(user, year, *, include_board=False):
    calendars = AdventCalendar.objects.all()
    if not include_board:
        calendars = calendars.defer("board_design")
    return get_object_or_404(
        calendars, year=year, is_published=True, players__user=user, players__is_active=True,
    )


@never_cache
@login_required
@require_safe
def player_calendar(request, year):
    calendar = _player_calendar_for(request.user, year, include_board=True)
    days = {
        day.day_number: day
        for day in calendar.days.only(
            "calendar", "day_number", "title", "is_published", "is_neutralized", "starts_at", "ends_at",
        )
    }
    submissions = dict(
        with_correction_points(_player_submissions(request.user, year=year))
        .values_list("day_id", "correction_points")
    )
    cells = [
        _player_cell(cell, days.get(cell["day_number"]), year, submissions)
        for cell in calendar.board_design["cells"]
    ]
    return render(request, "games/calendar.html", {
        "calendar": calendar, "year": year, "ranking_year": year, "cells": cells,
        "show_story_figures": figures_are_visible(calendar),
    })


@never_cache
@login_required
@require_safe
def leaderboard(request, year):
    calendar = _player_calendar_for(request.user, year)
    results = (
        with_scores(calendar.players.filter(is_active=True))
        .order_by("-score", "pk")
        .values("user_id", "user__nickname", "score", "balance")
    )
    ranking = []
    previous_score = None
    current_rank = 0
    own_totals = {}
    for position, result in enumerate(results, start=1):
        if result["score"] != previous_score:
            current_rank = position
            previous_score = result["score"]
        if result["user_id"] == request.user.pk:
            own_totals = {"score": result["score"], "balance": result["balance"]}
        ranking.append({
            "rank": current_rank, "nickname": result["user__nickname"], "score": result["score"],
        })
    return render(request, "games/leaderboard.html", {
        "calendar": calendar, "ranking": ranking, "own_totals": own_totals,
        "answered_days": _player_submissions(request.user, year=year).order_by()
        .values("day_id").distinct().count(),
        "playable_days": calendar.days.playable().count(),
    })


@never_cache
@login_required
@require_safe
def day_detail(request, year, day_number):
    return _render_day(request, _get_player_day(request.user, year, day_number))


def _get_player_day(user, year, day_number):
    return get_object_or_404(
        _player_days(user).defer("expected_answer", "answer_explanation"),
        calendar__year=year, day_number=day_number,
    )


def _render_day(request, day, *, form=None, confirmation=None, confirmation_token=""):
    year = day.calendar.year
    available = day.is_available
    show_solution = not available and day.can_view_solution
    if not (available or show_solution):
        raise Http404

    submission = _player_submissions(request.user, year=year).filter(day=day).first()
    correction = submission.corrections.first() if submission else None
    options, targets, doubled, attempt = puzzle_options(request.user, day)
    if available and (not submission or submission.attempt_number < attempt):
        form = form if form is not None else PlayerAnswerForm(day)
    else:
        form = None
        confirmation = None

    is_choice = day.question_type != AdventDay.QuestionType.TEXT
    choices = list(form.option_labels.values()) if form else []
    solution = None
    if show_solution:
        solution = {
            "answer": day.expected_answer if not is_choice else "",
            "correct_choices": (
                list(day.choices.filter(is_correct=True).values_list("text", flat=True))
                if is_choice else []
            ),
            "explanation": day.answer_explanation,
        }
    return render(request, "games/day.html", {
        "calendar": day.calendar,
        "year": year,
        "ranking_year": year,
        "day_number": day.day_number,
        "title": day.title,
        "description": day.description,
        "ends_at": day.ends_at,
        "image_url": day.image.url if day.image else "",
        "choices": choices,
        "solution": solution,
        "submission": submission,
        "correction": correction,
        "answer_form": form,
        "bonus_options": options, "copy_targets": targets, "doubled": doubled, "potential_points": day.points * (2 if doubled else 1),
        "confirmation": confirmation,
        "confirmation_token": confirmation_token,
    })


@never_cache
@login_required
@require_POST
def day_answer(request, year, day_number):
    day = _get_player_day(request.user, year, day_number)
    if not day.is_available:
        raise Http404

    action = request.POST.get("action", "preview")
    if action in ("confirm", "edit"):
        try:
            confirmed = signing.loads(
                request.POST.get("confirmation_token", ""), salt=ANSWER_CONFIRMATION_SALT,
            )
        except signing.BadSignature:
            return HttpResponseBadRequest("La confirmation est invalide.")
        if (confirmed["user"], confirmed["day"]) != (request.user.pk, day.pk):
            return HttpResponseBadRequest("La confirmation est invalide.")
        data = {"answer": confirmed["answer"]}
        if action == "confirm":
            try:
                _, created = submit_answer(user=request.user, day=day, data=data, attempt_number=confirmed.get("attempt", 1))
            except ValidationError as error:
                messages.error(request, error.messages[0])
            else:
                if created:
                    messages.success(request, "Ta réponse a été enregistrée.")
            return redirect("games:day_detail", year=year, day_number=day_number)
        return _render_day(request, day, form=PlayerAnswerForm(day, data))

    if action != "preview":
        return HttpResponseBadRequest("Action invalide.")
    form = PlayerAnswerForm(day, request.POST)
    if not form.is_valid():
        return _render_day(request, day, form=form)
    token = signing.dumps(
        {"user": request.user.pk, "day": day.pk, "answer": form.cleaned_data["answer"], "attempt": puzzle_options(request.user, day)[3]},
        salt=ANSWER_CONFIRMATION_SALT,
    )
    return _render_day(
        request, day, form=form, confirmation=form.answer_values(), confirmation_token=token,
    )


@never_cache
@login_required
@require_safe
def day_image(request, year, day_number):
    user = request.user
    can_preview = user.is_active and user.is_staff and (
        user.has_perm("games.view_adventday") or user.has_perm("games.change_adventday")
    )
    days = (
        AdventDay.objects.select_related("calendar") if can_preview else _player_days(user)
    ).only("calendar__is_published", "is_published", "is_neutralized", "starts_at", "image")
    day = get_object_or_404(days, calendar__year=year, day_number=day_number)
    if not day.image or (not can_preview and not day.can_view_question):
        raise Http404

    content_type, _ = guess_type(day.image.name)
    if not content_type or not content_type.startswith("image/") or content_type == "image/svg+xml":
        raise Http404
    try:
        image = day.image.storage.open(day.image.name, "rb")
    except FileNotFoundError as error:
        raise Http404 from error
    return FileResponse(image, content_type=content_type)


@never_cache
@login_required
@require_safe
def trophy_gallery(request, year):
    calendar = _player_calendar_for(request.user, year)
    participation = get_object_or_404(calendar.players, user=request.user, is_active=True)
    awards = TrophyAward.objects.filter(trophy__calendar=calendar, revoked_at__isnull=True)
    own = {award.trophy_id: award for award in awards.filter(participation=participation)}
    claimed = set(awards.values_list("trophy_id", flat=True))
    now = timezone.now()
    entries = []
    icons = {"sherlock-holmes", "the-flash", "precoce", "the-ender", "ducobu", "cresus", "le-fan", "james-bond", "la-menace"}
    for trophy in Trophy.objects.filter(calendar=calendar, is_published=True):
        award = own.get(trophy.pk)
        if award:
            state, label = "earned", "Obtenu"
        elif trophy.single_winner and trophy.pk in claimed:
            state, label = "claimed", "Déjà attribué"
        elif calendar.is_finalized or (trophy.ends_at and now >= trophy.ends_at):
            state, label = "closed", "Terminé"
        elif not trophy.is_active or (trophy.starts_at and now < trophy.starts_at):
            state, label = "upcoming", "À venir"
        else:
            state, label = "available", "À débloquer"
        entries.append({
            "name": trophy.name, "description": "Une condition mystérieuse…" if trophy.is_secret else trophy.description,
            "points": award.points if award else trophy.points, "state": state, "label": label,
            "illustration": trophy.illustration if trophy.illustration in icons else "generic",
            "granted_at": award.granted_at if award else None,
            "single_winner": trophy.single_winner,
        })
    return render(request, "games/trophies.html", {
        "calendar": calendar, "entries": entries,
        "earned_count": sum(entry["state"] == "earned" for entry in entries),
        "trophy_count": len(entries), "earned_points": sum(entry["points"] for entry in entries if entry["state"] == "earned"),
    })


@never_cache
@login_required
@require_POST
def day_bonus(request, year, day_number):
    day = _get_player_day(request.user, year, day_number)
    try:
        use_puzzle_bonus(user=request.user, day=day, kind=request.POST.get('kind'), target_id=request.POST.get('target') or None)
    except (ValidationError, ValueError) as error:
        messages.error(request, error.messages[0] if isinstance(error, ValidationError) else 'Cible invalide.')
    else:
        messages.success(request, 'Bonus utilisé.')
    return redirect('games:day_detail', year=year, day_number=day_number)
