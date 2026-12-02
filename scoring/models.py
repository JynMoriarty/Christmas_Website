from django.conf import settings
from django.core.exceptions import ValidationError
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
    base_points = models.PositiveIntegerField(null=True, blank=True, verbose_name="Points de base")
    points = models.PositiveIntegerField(verbose_name="Points finaux")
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


class Trophy(models.Model):
    calendar = models.ForeignKey("games.AdventCalendar", on_delete=models.PROTECT, related_name="trophies")
    name = models.CharField(max_length=100)
    description = models.TextField()
    points = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    single_winner = models.BooleanField(default=False)
    is_secret = models.BooleanField(default=False)
    is_published = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    position = models.PositiveIntegerField(default=0)
    illustration = models.SlugField(max_length=50, blank=True)

    class Meta:
        ordering = ["position", "pk"]
        verbose_name = "Trophée"
        verbose_name_plural = "Trophées"
        constraints = [
            models.UniqueConstraint(fields=["calendar", "name"], name="unique_trophy_name_per_calendar"),
            models.CheckConstraint(condition=models.Q(points__gt=0), name="trophy_points_positive"),
            models.CheckConstraint(condition=models.Q(starts_at__isnull=True) | models.Q(ends_at__isnull=True) | models.Q(starts_at__lt=models.F("ends_at")), name="trophy_dates_ordered"),
        ]

    def __str__(self):
        return self.name


class TrophyAward(models.Model):
    trophy = models.ForeignKey(Trophy, on_delete=models.CASCADE, related_name="awards")
    participation = models.ForeignKey("games.PlayerSeason", on_delete=models.PROTECT, related_name="trophy_awards")
    submission = models.ForeignKey(Submission, on_delete=models.PROTECT, null=True, blank=True, related_name="trophy_awards")
    points = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    granted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="trophy_awards_granted")
    granted_at = models.DateTimeField(auto_now_add=True)
    revoked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="trophy_awards_revoked")
    revoked_at = models.DateTimeField(null=True, blank=True)
    revocation_reason = models.CharField(max_length=250, blank=True)
    # Set by the future attribution service, not by the player.
    single_winner = models.BooleanField(default=False)

    class Meta:
        ordering = ["-granted_at", "-pk"]
        verbose_name = "Attribution de trophée"
        verbose_name_plural = "Attributions de trophées"
        constraints = [
            models.CheckConstraint(condition=models.Q(points__gt=0), name="trophy_award_points_positive"),
            models.UniqueConstraint(fields=["trophy", "participation"], condition=models.Q(revoked_at__isnull=True), name="unique_active_trophy_per_player"),
            models.UniqueConstraint(fields=["trophy"], condition=models.Q(revoked_at__isnull=True, single_winner=True), name="unique_active_single_winner"),
            models.CheckConstraint(condition=(models.Q(revoked_at__isnull=True, revoked_by__isnull=True) | models.Q(revoked_at__isnull=False, revoked_by__isnull=False)), name="trophy_revocation_pair"),
        ]

    def clean(self):
        super().clean()
        if self.trophy_id and self.participation_id:
            if self.trophy.calendar_id != self.participation.calendar_id:
                raise ValidationError("Le trophée et le joueur doivent appartenir à la même édition.")
        if self.submission_id and self.submission.participation_id != self.participation_id:
            raise ValidationError("La réponse doit appartenir au joueur récompensé.")

    def __str__(self):
        return f"{self.trophy} · {self.participation}"
