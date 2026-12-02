
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import (
    MinValueValidator,
    MaxValueValidator,
)
from django.db import models, router, transaction
from django.utils import timezone

from .design.generator import generate_calendar_design
from .fields import AdventImageField
from .layout import generate_calendar_layout


def advent_image_path(instance, filename):
    return (
        f"calendars/{instance.calendar.year}/"
        f"day_{instance.day_number:02d}/{filename}"
    )


# ==========================================
# ÉDITIONS ANNUELLES
# ==========================================

class AdventCalendarQuerySet(models.QuerySet):
    snapshot_fields = frozenset({"is_published", "is_finalized", "layout_seed", "board_design"})

    def running_at(self, instant):
        return self.filter(is_published=True, is_finalized=False, starts_at__lte=instant, ends_at__gt=instant)

    def _check_snapshot_fields(self, fields):
        if self.snapshot_fields.intersection(fields):
            raise ValueError("Modifiez la publication, la clôture ou le plateau avec AdventCalendar.save().")

    def update(self, **kwargs):
        self._check_snapshot_fields(kwargs)
        return super().update(**kwargs)

    def bulk_update(self, objs, fields, batch_size=None):
        fields = tuple(fields)
        self._check_snapshot_fields(fields)
        return super().bulk_update(objs, fields, batch_size=batch_size)

    def bulk_create(
        self, objs, batch_size=None, ignore_conflicts=False, update_conflicts=False,
        update_fields=None, unique_fields=None,
    ):
        if update_fields is not None:
            update_fields = tuple(update_fields)
            self._check_snapshot_fields(update_fields)
        objs = list(objs)
        if any(obj.is_published or obj.is_finalized or obj.board_design is not None for obj in objs):
            raise ValueError("Publiez chaque édition avec AdventCalendar.save().")
        return super().bulk_create(
            objs, batch_size=batch_size, ignore_conflicts=ignore_conflicts,
            update_conflicts=update_conflicts, update_fields=update_fields,
            unique_fields=unique_fields,
        )


class AdventCalendar(models.Model):

    objects = AdventCalendarQuerySet.as_manager()

    year = models.PositiveIntegerField(
        unique=True,
        validators=[
            MinValueValidator(2026),
            MaxValueValidator(9999),
        ],
        verbose_name="Année",
    )

    title = models.CharField(
        max_length=150,
        verbose_name="Titre",
    )

    description = models.TextField(
        blank=True,
        verbose_name="Description",
    )

    starts_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Date et heure de début",
    )

    ends_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Date et heure de fin",
    )

    registration_enabled = models.BooleanField(
        default=False,
        verbose_name="Inscriptions ouvertes",
    )

    is_published = models.BooleanField(
        default=False,
        verbose_name="Publié",
    )

    layout_seed = models.PositiveBigIntegerField(
        null=True,
        blank=True,
        validators=[MaxValueValidator(4294967295)],
        verbose_name="Graine du plateau",
        help_text="Laisser vide pour utiliser l’année. Enregistre la disposition choisie à la première publication.",
    )

    board_design = models.JSONField(null=True, blank=True, editable=False)

    is_finalized = models.BooleanField(
        default=False,
        verbose_name="Édition clôturée",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    def save(self, *, force_insert=False, force_update=False, using=None, update_fields=None):
        using = using or router.db_for_write(type(self), instance=self)
        if update_fields is not None:
            update_fields = frozenset(update_fields)
            if not AdventCalendarQuerySet.snapshot_fields.intersection(update_fields):
                return super().save(
                    using=using, force_insert=force_insert, force_update=force_update,
                    update_fields=update_fields,
                )

        with transaction.atomic(using=using):
            stored = (
                type(self).objects.using(using).select_for_update()
                .values("board_design", "is_published", "is_finalized", "layout_seed", "year")
                .filter(pk=self.pk).first()
                if self.pk is not None else None
            )
            if (
                stored and stored["is_finalized"] and not self.is_finalized
                and (update_fields is None or "is_finalized" in update_fields)
            ):
                raise ValidationError("Une édition clôturée définitivement ne peut pas être rouverte.")
            self.board_design = stored["board_design"] if stored else None
            if self.board_design is not None:
                self.layout_seed = stored["layout_seed"]
            else:
                publishing = (
                    self.is_published
                    if update_fields is None or "is_published" in update_fields
                    else stored and stored["is_published"]
                )
                if publishing:
                    seed = self.layout_seed
                    year = self.year
                    if update_fields is not None and stored:
                        if "layout_seed" not in update_fields:
                            seed = stored["layout_seed"]
                        if "year" not in update_fields:
                            year = stored["year"]
                    self.board_design = generate_calendar_design(
                        generate_calendar_layout(seed=seed if seed is not None else year)
                    )
                    if update_fields is not None:
                        update_fields |= {"board_design"}

            return super().save(
                using=using, force_insert=force_insert, force_update=force_update,
                update_fields=update_fields,
            )

    def validate_constraints(self, exclude=None):
        # Le plateau sera créé au moment de l'écriture de la publication.
        if self.board_design is None:
            exclude = set(exclude or ()) | {"board_design"}
        super().validate_constraints(exclude=exclude)

    def clean(self):

        super().clean()

        # ==========================================
        # VALIDATION DES DATES DE L'ÉDITION
        # ==========================================

        if self.starts_at and self.ends_at:

            if self.ends_at <= self.starts_at:
                raise ValidationError({
                    "ends_at": (
                        "La fin doit être postérieure "
                        "au début."
                    )
                })

        # ==========================================
        # VALIDATION DE LA PUBLICATION
        # ==========================================

        if self.is_published:

            if not self.starts_at or not self.ends_at:
                raise ValidationError(
                    "Une édition publiée doit avoir "
                    "une date de début et de fin."
                )

        # ==========================================
        # VALIDATION DE LA CLÔTURE
        # ==========================================

        if self.is_finalized:

            if not self.ends_at:
                raise ValidationError(
                    "L'édition doit avoir une date de fin."
                )

            if timezone.now() < self.ends_at:
                raise ValidationError(
                    "L'édition ne peut pas être clôturée "
                    "avant sa date de fin."
                )

            if self.registration_enabled:
                raise ValidationError({
                    "registration_enabled": (
                        "Ferme les inscriptions avant "
                        "de clôturer l'édition."
                    )
                })

        # ==========================================
        # COHÉRENCE AVEC LES DATES DES ÉNIGMES
        # ==========================================

        if self.pk:

            days = self.days.all()

            if self.starts_at and days.filter(
                starts_at__lt=self.starts_at
            ).exists():

                raise ValidationError({
                    "starts_at": (
                        "Une énigme commence avant "
                        "cette date."
                    )
                })

            if self.ends_at and days.filter(
                ends_at__gt=self.ends_at
            ).exists():

                raise ValidationError({
                    "ends_at": (
                        "Une énigme se termine après "
                        "cette date."
                    )
                })


        
    @property
    def is_running(self):
        now = timezone.now()

        return bool(
            self.is_published
            and not self.is_finalized
            and self.starts_at
            and self.ends_at
            and self.starts_at <= now < self.ends_at
        )

    @property
    def can_join(self):
        return bool(
            self.is_published
            and self.registration_enabled
            and not self.is_finalized
            and self.ends_at
            and timezone.now() < self.ends_at
        )

    @property
    def shop_is_open(self):
        return self.is_running

    @property
    def status(self):
        now = timezone.now()

        if self.is_finalized:
            return "Clôturée"

        if not self.is_published:
            return "Brouillon"

        if not self.starts_at or not self.ends_at:
            return "Non configurée"

        if now < self.starts_at:
            return "À venir"

        if now >= self.ends_at:
            return "En correction"

        return "En cours"

    class Meta:
        ordering = ["-year"]
        base_manager_name = "objects"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(is_published=False) | models.Q(board_design__isnull=False),
                name="published_calendar_has_board",
            ),
        ]

        verbose_name = "Calendrier de l'Avent"
        verbose_name_plural = "Calendriers de l'Avent"

    def __str__(self):
        return f"{self.title} ({self.year})"


class StoryFigureVisibility(models.Model):
    class Mode(models.TextChoices):
        HIDDEN = "hidden", "Masqués"
        VISIBLE = "visible", "Visibles"
        SCHEDULED = "scheduled", "Programmés"

    calendar = models.OneToOneField(
        AdventCalendar, on_delete=models.CASCADE, related_name="figure_visibility", verbose_name="Édition",
    )
    mode = models.CharField(max_length=9, choices=Mode, default=Mode.HIDDEN, verbose_name="Mode de visibilité")
    reveal_at = models.DateTimeField(null=True, blank=True, verbose_name="Date et heure de révélation")

    def clean(self):
        super().clean()
        if self.mode == self.Mode.SCHEDULED and self.reveal_at is None:
            raise ValidationError({"reveal_at": "Indique une date et une heure pour programmer la révélation."})

    class Meta:
        verbose_name = "Visibilité des lutins"
        verbose_name_plural = "Visibilité des lutins"
        default_permissions = ("view", "change")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(mode__in=("hidden", "visible")) | models.Q(mode="scheduled", reveal_at__isnull=False),
                name="story_figure_visibility_valid_schedule",
            ),
        ]


# ==========================================
# ÉNIGMES
# ==========================================

class AdventDayQuerySet(models.QuerySet):
    def playable(self):
        return self.filter(is_neutralized=False)

    def update(self, **kwargs):
        if "is_neutralized" in kwargs:
            raise ValueError("Utilisez AdventDay.save() pour neutraliser ou réactiver une journée.")
        return super().update(**kwargs)

    def bulk_update(self, objs, fields, batch_size=None):
        fields = tuple(fields)
        if "is_neutralized" in fields:
            raise ValueError("Utilisez AdventDay.save() pour neutraliser ou réactiver une journée.")
        return super().bulk_update(objs, fields, batch_size=batch_size)

    def bulk_create(
        self, objs, batch_size=None, ignore_conflicts=False, update_conflicts=False,
        update_fields=None, unique_fields=None,
    ):
        objs = list(objs)
        if update_fields is not None:
            update_fields = tuple(update_fields)
        if "is_neutralized" in (update_fields or ()) or any(day.is_neutralized for day in objs):
            raise ValueError("Utilisez AdventDay.save() pour neutraliser ou réactiver une journée.")
        return super().bulk_create(
            objs, batch_size=batch_size, ignore_conflicts=ignore_conflicts,
            update_conflicts=update_conflicts, update_fields=update_fields, unique_fields=unique_fields,
        )


class AdventDay(models.Model):

    objects = AdventDayQuerySet.as_manager()

    class QuestionType(models.TextChoices):

        TEXT = "text", "Réponse libre"

        SINGLE = "single", "Choix unique (QCU)"

        MULTIPLE = "multiple", "Choix multiple (QCM)"

    calendar = models.ForeignKey(
        AdventCalendar,
        on_delete=models.CASCADE,
        related_name="days",
        verbose_name="Calendrier",
    )

    day_number = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(24),
        ],
        verbose_name="Numéro de la case",
    )
    
    title = models.CharField(
        max_length=150,
        blank=True,
        verbose_name="Titre de l'énigme",
    )

    description = models.TextField(
        blank=True,
        verbose_name="Consigne",
    )


    expected_answer = models.TextField(
        blank=True,
        verbose_name="Réponse attendue",
        help_text=(
            "Réponse dévoilée aux participants "
            "après la fermeture de l'énigme."
        ),
    )

    answer_explanation = models.TextField(
        blank=True,
        verbose_name="Explication de la réponse",
        help_text=(
            "Explication accessible aux participants "
            "après la fermeture de l'énigme."
        ),
    )

    grading_notes = models.TextField(
        blank=True,
        verbose_name="Notes privées de correction",
        help_text=(
            "Barème et informations réservés "
            "aux administrateurs."
        ),
    )

    question_type = models.CharField(
        max_length=10,
        choices=QuestionType.choices,
        default=QuestionType.TEXT,
        verbose_name="Type de question",
    )
    image = AdventImageField(
        upload_to=advent_image_path,
        blank=True,
        verbose_name="Image de l'énigme",
    )

    starts_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Date et heure d'ouverture",
    )

    ends_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Date et heure de fermeture",
    )

    points = models.PositiveIntegerField(
        default=10,
        verbose_name="Points maximum de référence",
    )


    is_published = models.BooleanField(
        default=False,
        verbose_name="Publié",
    )

    is_neutralized = models.BooleanField(
        default=False,
        verbose_name="Journée neutralisée",
        help_text="Conserve la case sur le plateau et l'exclut du jeu et de la progression.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

        
    def _validate_neutralization(self, previous, using, *, lock=False):
        if self.is_neutralized == (previous.is_neutralized if previous else False):
            return
        calendar_id = previous.calendar_id if previous else self.calendar_id
        if not calendar_id:
            return
        calendars = AdventCalendar.objects.using(using)
        if lock:
            calendars = calendars.select_for_update()
        if calendars.values_list("is_finalized", flat=True).get(pk=calendar_id):
            raise ValidationError({"is_neutralized": "Cette édition est clôturée définitivement."})
        if self.is_neutralized and self.pk and self.submissions.using(using).exists():
            raise ValidationError({"is_neutralized": "Cette énigme a déjà reçu des réponses."})

    def save(self, *, using=None, update_fields=None, **kwargs):
        using = using or router.db_for_write(type(self), instance=self)
        if update_fields is not None:
            update_fields = frozenset(update_fields)
            if "is_neutralized" not in update_fields:
                return super().save(using=using, update_fields=update_fields, **kwargs)
        if self.pk is None and not self.is_neutralized:
            return super().save(using=using, update_fields=update_fields, **kwargs)
        with transaction.atomic(using=using):
            previous = self._previous_neutralization(using)
            self._validate_neutralization(previous, using, lock=True)
            return super().save(using=using, update_fields=update_fields, **kwargs)

    def _previous_neutralization(self, using):
        return (
            type(self).objects.using(using).only("is_neutralized", "calendar")
            .filter(pk=self.pk).first()
            if self.pk is not None else None
        )

    def clean(self):

        super().clean()
        using = router.db_for_write(type(self), instance=self)
        self._validate_neutralization(self._previous_neutralization(using), using)

        # ==========================================
        # PROTECTION DES ÉNIGMES TERMINÉES
        # ==========================================

        if self.pk:

            previous = AdventDay.objects.filter(
                pk=self.pk
            ).first()

            if (
                previous
                and previous.is_published
                and previous.ends_at
                and previous.ends_at <= timezone.now()
            ):

                if self.ends_at != previous.ends_at:
                    raise ValidationError({
                        "ends_at": (
                            "Impossible de modifier la date "
                            "de fermeture d'une énigme "
                            "déjà terminée."
                        )
                    })

                if self.starts_at != previous.starts_at:
                    raise ValidationError({
                        "starts_at": (
                            "Impossible de modifier la date "
                            "d'ouverture d'une énigme "
                            "déjà terminée."
                        )
                    })

                if not self.is_published:
                    raise ValidationError({
                        "is_published": (
                            "Impossible de dépublier une "
                            "énigme déjà terminée."
                        )
                    })

        # ==========================================
        # VALIDATION DES DATES
        # ==========================================

        if self.starts_at and self.ends_at:

            if self.ends_at <= self.starts_at:
                raise ValidationError({
                    "ends_at": (
                        "La fermeture doit être "
                        "postérieure à l'ouverture."
                    )
                })

        # ==========================================
        # VALIDATION DE LA PUBLICATION
        # ==========================================

        if self.is_published and not self.is_neutralized:

            if not self.starts_at or not self.ends_at:
                raise ValidationError(
                    "Une énigme publiée doit avoir "
                    "une date d'ouverture et de fermeture."
                )

            if (
                self.question_type == self.QuestionType.TEXT
                and not self.expected_answer.strip()
            ):
                raise ValidationError({
                    "expected_answer": (
                        "Renseigne la réponse attendue "
                        "avant de publier cette énigme."
                    )
                })

        # ==========================================
        # COHÉRENCE AVEC LES DATES DU CALENDRIER
        # ==========================================

        if self.calendar_id:

            calendar = self.calendar

            if (
                self.starts_at
                and calendar.starts_at
                and self.starts_at < calendar.starts_at
            ):
                raise ValidationError({
                    "starts_at": (
                        "L'énigme ne peut pas commencer "
                        "avant l'édition."
                    )
                })

            if (
                self.ends_at
                and calendar.ends_at
                and self.ends_at > calendar.ends_at
            ):
                raise ValidationError({
                    "ends_at": (
                        "L'énigme ne peut pas se terminer "
                        "après l'édition."
                    )
                })


    @property
    def is_available(self):
        now = timezone.now()

        return bool(
            not self.is_neutralized
            and self.calendar.is_running
            and self.is_published
            and self.starts_at
            and self.ends_at
            and self.starts_at <= now < self.ends_at
        )
    @property
    def base_attempts(self):
        return 0 if self.is_neutralized else 1

    @property
    def is_configured(self):
        return bool(self.title or self.description or self.image or self.starts_at or self.ends_at)

    @property
    def status(self):
        now = timezone.now()

        if self.is_neutralized:
            return "Neutralisée"

        if not self.is_published:
            return "Brouillon"

        if not self.calendar.is_published:
            return "Calendrier non publié"

        if not self.starts_at or not self.ends_at:
            return "Non configurée"

        if self.calendar.is_finalized:
            return "Archivée"

        if now >= self.ends_at:
            return "Expirée"

        if now < self.starts_at:
            return "Verrouillée"

        if self.is_available:
            return "Disponible"

        return "Indisponible"

    @property
    def has_started(self):

        return bool(
            self.starts_at
            and timezone.now() >= self.starts_at
        )

    @property
    def has_ended(self):

        return bool(
            self.ends_at
            and timezone.now() >= self.ends_at
        )

    @property
    def can_view_question(self):

        return bool(
            not self.is_neutralized
            and self.calendar.is_published
            and self.is_published
            and self.has_started
        )

    @property
    def can_view_solution(self):

        return bool(
            self.can_view_question
            and self.has_ended
        )

    class Meta:
        ordering = ["calendar", "day_number"]
        base_manager_name = "objects"

        verbose_name = "Énigme quotidienne"
        verbose_name_plural = "Énigmes quotidiennes"

        constraints = [
            models.UniqueConstraint(
                fields=["calendar", "day_number"],
                name="unique_calendar_day",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    day_number__gte=1,
                    day_number__lte=24,
                ),
                name="valid_advent_day",
            ),
           
        ]

    def __str__(self):
        return (
            f"Case {self.day_number} "
            f"— Édition {self.calendar.year}"
        )


# ==========================================
# PARTICIPATIONS ANNUELLES
# ==========================================

class PlayerSeason(models.Model):

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="seasons",
        verbose_name="Joueur",
    )

    calendar = models.ForeignKey(
        AdventCalendar,
        on_delete=models.PROTECT,
        related_name="players",
        verbose_name="Édition",
    )

    joined_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Date d'inscription",
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name="Participation active",
    )

    class Meta:
        ordering = ["-calendar__year", "user__nickname"]

        verbose_name = "Participation"
        verbose_name_plural = "Participations"

        constraints = [
            models.UniqueConstraint(
                fields=["user", "calendar"],
                name="unique_player_season",
            )
        ]

    def __str__(self):
        return (
            f"{self.user.nickname} "
            f"— {self.calendar.year}"
        )


# ==========================================
# PROPOSITIONS DE RÉPONSE
# ==========================================

class AnswerChoice(models.Model):

    day = models.ForeignKey(
        AdventDay,
        on_delete=models.CASCADE,
        related_name="choices",
        verbose_name="Énigme",
    )

    text = models.CharField(
        max_length=500,
        verbose_name="Proposition de réponse",
    )

    position = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        verbose_name="Ordre d'affichage",
    )

    is_correct = models.BooleanField(
        default=False,
        verbose_name="Bonne réponse",
    )

    class Meta:

        ordering = ["position", "pk"]

        verbose_name = "Proposition de réponse"
        verbose_name_plural = "Propositions de réponse"

    def __str__(self):
        return self.text
