from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from games.models import AdventCalendar, AdventDay, PlayerSeason

from .forms import PlayerAnswerForm
from .models import FIRST_ATTEMPT, AnswerCorrection, ManualBonus, Submission, Trophy, TrophyAward


def _lock_calendar(calendar_id):
    AdventCalendar.objects.filter(pk=calendar_id).update(year=F("year"))
    return AdventCalendar.objects.select_for_update().defer("board_design").get(pk=calendar_id)


def _check_staff(user, permission):
    if not (user.is_active and user.is_staff and user.has_perm(permission)):
        raise PermissionDenied


def _check_results_open(calendar):
    if calendar.is_finalized:
        raise ValidationError("Cette édition est clôturée définitivement.")


@transaction.atomic
def submit_answer(*, user, day, data, attempt_number=FIRST_ATTEMPT):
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
    from shop.models import PuzzleUse, ShopItem
    allowed = 2 if PuzzleUse.objects.filter(participation=participation, day=day, kind=ShopItem.Kind.JOKER).exists() else 1
    if attempt_number not in (1, 2) or attempt_number > allowed or (attempt_number == 2 and not Submission.objects.filter(participation=participation, day=day, attempt_number=1).exists()):
        raise ValidationError("Tentative non autorisée.")
    return Submission.objects.get_or_create(
        participation=participation, day=day, attempt_number=attempt_number,
        defaults=form.answer_values(),
    )


@transaction.atomic
def grade_submission(*, submission, points, comment, grader, final_points=None):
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

    from shop.models import PuzzleUse, ShopItem
    multiplier = 2 if PuzzleUse.objects.filter(participation=submission.participation, day=submission.day, kind=ShopItem.Kind.DOUBLE).exists() else 1
    final = points * multiplier if final_points is None else final_points
    if type(final) is not int or not 0 <= final <= 2147483647:
        raise ValidationError("Montant final invalide.")
    previous = submission.corrections.first()
    if previous and (previous.points, previous.base_points if previous.base_points is not None else previous.points, previous.comment) == (final, points, comment):
        return previous
    return AnswerCorrection.objects.create(
        submission=submission, points=final, base_points=points, comment=comment, corrected_by=grader,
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


def eligible_trophies(participation):
    active = TrophyAward.objects.filter(revoked_at__isnull=True)
    return Trophy.objects.filter(
        calendar_id=participation.calendar_id, is_active=True, is_published=True,
    ).exclude(pk__in=active.filter(participation=participation).values("trophy_id")).exclude(
        single_winner=True, pk__in=active.values("trophy_id"),
    )


@transaction.atomic
def grant_trophy(*, trophy, participation, grader, submission=None):
    _check_staff(grader, "scoring.add_trophyaward")
    calendar = _lock_calendar(participation.calendar_id)
    _check_results_open(calendar)
    participation = PlayerSeason.objects.get(pk=participation.pk, calendar=calendar)
    trophy = Trophy.objects.select_for_update().get(pk=trophy.pk)
    if not participation.is_active or not eligible_trophies(participation).filter(pk=trophy.pk).exists():
        raise ValidationError("Ce trophée ne peut pas être attribué à ce joueur.")
    if submission is not None:
        submission = Submission.objects.get(pk=submission.pk)
        if submission.participation_id != participation.pk or submission.day.calendar_id != calendar.pk or submission.day.is_neutralized:
            raise ValidationError("Cette réponse ne correspond pas au joueur ou à l’édition.")
    award = TrophyAward(trophy=trophy, participation=participation, submission=submission,
                        points=trophy.points, single_winner=trophy.single_winner, granted_by=grader)
    award.full_clean()
    try:
        with transaction.atomic():
            award.save(force_insert=True)
    except IntegrityError as error:
        raise ValidationError("Ce trophée a déjà été attribué.") from error
    return award


@transaction.atomic
def revoke_trophy(*, award, grader, reason):
    _check_staff(grader, "scoring.change_trophyaward")
    calendar = _lock_calendar(award.participation.calendar_id)
    _check_results_open(calendar)
    award = TrophyAward.objects.select_for_update().get(pk=award.pk)
    reason = reason.strip()
    if award.revoked_at or not reason or len(reason) > 250:
        raise ValidationError("Attribution déjà annulée ou motif invalide (1 à 250 caractères).")
    award.revoked_at = timezone.now()
    award.revoked_by = grader
    award.revocation_reason = reason
    award.full_clean()
    award.save(update_fields=["revoked_at", "revoked_by", "revocation_reason"])
    return award
