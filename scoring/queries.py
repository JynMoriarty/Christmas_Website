from django.db.models import Count, F, IntegerField, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from .models import FIRST_ATTEMPT, AnswerCorrection, ManualBonus, Submission


def with_correction_points(submissions):
    latest = AnswerCorrection.objects.filter(submission_id=OuterRef("pk")).order_by("-pk")
    return submissions.annotate(correction_points=Subquery(latest.values("points")[:1]))


def with_scores(participations):
    answers = with_correction_points(Submission.objects.filter(
        participation_id=OuterRef("pk"), attempt_number=FIRST_ATTEMPT, day__is_neutralized=False,
    )).order_by().values("participation_id").annotate(total=Sum("correction_points"))
    bonuses = ManualBonus.objects.filter(participation_id=OuterRef("pk")).order_by().values(
        "participation_id",
    ).annotate(total=Sum("points"))
    return participations.annotate(
        answer_points=Coalesce(Subquery(answers.values("total"), output_field=IntegerField()), Value(0)),
        bonus_points=Coalesce(Subquery(bonuses.values("total"), output_field=IntegerField()), Value(0)),
        score=F("answer_points") + F("bonus_points"),
        balance=F("score"),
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
