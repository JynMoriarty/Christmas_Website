from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from games.models import AdventCalendar, AdventDay, PlayerSeason

from .forms import PlayerAnswerForm
from .models import FIRST_ATTEMPT, AnswerCorrection, ManualBonus, Submission


def _lock_calendar(calendar_id):
    return AdventCalendar.objects.select_for_update().defer("board_design").get(pk=calendar_id)


def _check_staff(user, permission):
    if not (user.is_active and user.is_staff and user.has_perm(permission)):
        raise PermissionDenied


def _check_results_open(calendar):
    if calendar.is_finalized:
        raise ValidationError("Cette édition est clôturée définitivement.")


@transaction.atomic
def submit_answer(*, user, day, data):
    if not user.is_authenticated or not user.is_active:
        raise PermissionDenied
    calendar = _lock_calendar(day.calendar_id)
    day = AdventDay.objects.get(pk=day.pk, calendar=calendar)
    day.calendar = calendar
    participation = PlayerSeason.objects.select_for_update().filter(
        user=user, calendar=calendar, is_active=True,
    ).first()
    if participation is None:
        raise PermissionDenied
    if not day.is_available:
        raise ValidationError("Cette énigme n’accepte plus de réponse.")

    form = PlayerAnswerForm(day, data)
    if not form.is_valid():
        raise ValidationError("La réponse n’est plus valide pour cette énigme.")
    if not day.is_available:
        raise ValidationError("Cette énigme n’accepte plus de réponse.")
    return Submission.objects.get_or_create(
        participation=participation, day=day, attempt_number=FIRST_ATTEMPT,
        defaults=form.answer_values(),
    )


@transaction.atomic
def grade_submission(*, submission, points, comment, grader):
    _check_staff(grader, "scoring.change_submission")
    calendar = _lock_calendar(submission.day.calendar_id)
    submission = Submission.objects.select_related("day", "participation").get(
        pk=submission.pk, day__calendar=calendar,
    )
    _check_results_open(calendar)
    if submission.day.is_neutralized:
        raise ValidationError("Cette journée est neutralisée.")
    if submission.participation.calendar_id != calendar.pk:
        raise ValidationError("Cette réponse ne correspond pas à l’édition.")
    if type(points) is not int or not 0 <= points <= submission.day.points:
        raise ValidationError(f"Attribuez entre 0 et {submission.day.points} points.")
    comment = comment.strip()
    if len(comment) > 2000:
        raise ValidationError("Le commentaire ne peut pas dépasser 2 000 caractères.")

    previous = submission.corrections.first()
    if previous and (previous.points, previous.comment) == (points, comment):
        return previous
    return AnswerCorrection.objects.create(
        submission=submission, points=points, comment=comment, corrected_by=grader,
    )


@transaction.atomic
def grant_bonus(*, bonus, grader):
    _check_staff(grader, "scoring.add_manualbonus")
    participation = PlayerSeason.objects.get(pk=bonus.participation_id)
    calendar = _lock_calendar(participation.calendar_id)
    _check_results_open(calendar)
    bonus.granted_by = grader
    bonus.reason = bonus.reason.strip()
    bonus.full_clean()
    bonus.save(force_insert=True)
    return bonus
