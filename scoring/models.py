from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


FIRST_ATTEMPT = 1


class Submission(models.Model):
    participation = models.ForeignKey(
        "games.PlayerSeason", on_delete=models.PROTECT, related_name="submissions",
        verbose_name="Participation",
    )
    day = models.ForeignKey(
        "games.AdventDay", on_delete=models.PROTECT, related_name="submissions",
        verbose_name="Énigme",
    )
    attempt_number = models.PositiveIntegerField(
        default=FIRST_ATTEMPT, validators=[MinValueValidator(FIRST_ATTEMPT)],
        verbose_name="Tentative",
    )
    answer_text = models.TextField(blank=True, verbose_name="Réponse textuelle")
    selected_choices = models.JSONField(default=list, blank=True, verbose_name="Choix envoyés")
    submitted_at = models.DateTimeField(auto_now_add=True, verbose_name="Envoyée le")

    class Meta:
        ordering = ["-submitted_at", "-pk"]
        verbose_name = "Réponse envoyée"
        verbose_name_plural = "Réponses envoyées"
        constraints = [
            models.UniqueConstraint(
                fields=["participation", "day", "attempt_number"],
                name="unique_attempt_per_participation_and_day",
            ),
            models.CheckConstraint(
                condition=models.Q(attempt_number__gte=FIRST_ATTEMPT),
                name="scoring_attempt_number_positive",
            ),
        ]

    def __str__(self):
        return f"{self.participation.user.nickname} · {self.day} · tentative {self.attempt_number}"


class AnswerCorrection(models.Model):
    submission = models.ForeignKey(
        Submission, on_delete=models.PROTECT, related_name="corrections",
    )
    points = models.PositiveIntegerField(verbose_name="Points attribués")
    comment = models.TextField(max_length=2000, blank=True, verbose_name="Commentaire au joueur")
    corrected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="answer_corrections",
        verbose_name="Correcteur",
    )
    corrected_at = models.DateTimeField(auto_now_add=True, verbose_name="Corrigée le")

    class Meta:
        ordering = ["-pk"]
        verbose_name = "Correction"
        verbose_name_plural = "Corrections"


class ManualBonus(models.Model):
    participation = models.ForeignKey(
        "games.PlayerSeason", on_delete=models.PROTECT, related_name="manual_bonuses",
        verbose_name="Participation",
    )
    points = models.PositiveIntegerField(validators=[MinValueValidator(1)], verbose_name="Points")
    reason = models.CharField(max_length=250, verbose_name="Motif")
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="manual_bonuses_granted",
        verbose_name="Attribué par",
    )
    granted_at = models.DateTimeField(auto_now_add=True, verbose_name="Attribué le")

    class Meta:
        ordering = ["-granted_at", "-pk"]
        verbose_name = "Bonus manuel"
        verbose_name_plural = "Bonus manuels"
        constraints = [
            models.CheckConstraint(condition=models.Q(points__gt=0), name="manual_bonus_points_positive"),
        ]

    def __str__(self):
        return f"{self.participation.user.nickname} · {self.points} points"
