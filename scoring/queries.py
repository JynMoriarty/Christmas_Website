from django.db.models import Count, Exists, F, IntegerField, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from .models import FIRST_ATTEMPT, AnswerCorrection, ManualBonus, Submission, TrophyAward


def latest_attempts(submissions):
    later = Submission.objects.filter(participation_id=OuterRef("participation_id"), day_id=OuterRef("day_id"), attempt_number__gt=OuterRef("attempt_number"))
    return submissions.filter(~Exists(later))


def with_correction_points(submissions):
    latest = AnswerCorrection.objects.filter(submission_id=OuterRef("pk")).order_by("-pk")
    return submissions.annotate(correction_points=Subquery(latest.values("points")[:1]), correction_base=Subquery(latest.annotate(base=Coalesce("base_points", "points")).values("base")[:1]))


def with_scores(participations):
    answers = with_correction_points(latest_attempts(Submission.objects.filter(
        participation_id=OuterRef("pk"), day__is_neutralized=False,
    ))).order_by().values("participation_id").annotate(total=Sum("correction_points"), base_total=Sum("correction_base"))
    bonuses = ManualBonus.objects.filter(participation_id=OuterRef("pk")).order_by().values(
        "participation_id",
    ).annotate(total=Sum("points"))
    trophies = TrophyAward.objects.filter(participation_id=OuterRef("pk"), revoked_at__isnull=True).order_by().values("participation_id").annotate(total=Sum("points"))
    from shop.models import Purchase, ScoreEffect
    effects = ScoreEffect.objects.filter(participation_id=OuterRef("pk")).order_by().values("participation_id").annotate(total=Sum("points"))
    spending = Purchase.objects.filter(participation_id=OuterRef("pk")).order_by().values("participation_id").annotate(total=Sum("price"))
    return participations.annotate(
        spent_points=Coalesce(Subquery(spending.values("total"), output_field=IntegerField()), Value(0)),
        trophy_points=Coalesce(Subquery(trophies.values("total"), output_field=IntegerField()), Value(0)),
        answer_points=Coalesce(Subquery(answers.values("total"), output_field=IntegerField()), Value(0)),
        bonus_points=Coalesce(Subquery(bonuses.values("total"), output_field=IntegerField()), Value(0)),
        shop_points=Coalesce(Subquery(effects.values("total"), output_field=IntegerField()), Value(0)),
        score=F("answer_points") + F("bonus_points") + F("trophy_points") + F("shop_points"),
        base_answer_points=Coalesce(Subquery(answers.values("base_total"), output_field=IntegerField()), Value(0)),
        balance=F("base_answer_points") + F("bonus_points") + F("trophy_points") - F("spent_points"),
    )


def with_response_counts(participations):
    playable = Q(submissions__day__is_neutralized=False)
    return participations.annotate(
        response_count=Count("submissions", filter=playable, distinct=True),
        pending_count=Count(
            "submissions", filter=playable & Q(submissions__corrections__isnull=True), distinct=True,
        ),
        answered_day_count=Count("submissions__day", filter=playable, distinct=True),
    )
