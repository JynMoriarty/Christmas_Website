from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .design.generator import generate_calendar_design
from .layout import generate_calendar_layout
from .models import AdventCalendar, AdventDay, AnswerChoice, PlayerSeason


class BoardPublicationTests(TestCase):
    def setUp(self):
        now = timezone.now()
        self.settings = {
            "title": "Une édition",
            "starts_at": now - timedelta(hours=1),
            "ends_at": now + timedelta(days=1),
        }

    def test_publication_generates_once_and_subsequent_saves_keep_the_snapshot(self):
        calendar = AdventCalendar.objects.create(year=2026, layout_seed=0, **self.settings)
        stale = AdventCalendar.objects.get(pk=calendar.pk)
        self.assertIsNone(calendar.board_design)

        calendar.is_published = True
        calendar.full_clean()
        calendar.save(update_fields=["is_published"])
        calendar.refresh_from_db()
        expected = generate_calendar_design(generate_calendar_layout(seed=0))
        self.assertEqual(calendar.board_design, expected)

        with patch("games.models.generate_calendar_layout") as generate:
            stale.title = "Titre modifié"
            stale.is_published = True
            stale.layout_seed = 42
            stale.save()
            calendar.refresh_from_db()
            self.assertEqual(calendar.layout_seed, 0)
            self.assertEqual(calendar.title, "Titre modifié")
            calendar.is_published = False
            calendar.save(update_fields=["is_published"])
            calendar.is_published = True
            calendar.board_design = {"cells": []}
            calendar.save(update_fields=["is_published", "board_design"])
            generate.assert_not_called()

        calendar.refresh_from_db()
        self.assertEqual(calendar.board_design, expected)

    def test_creation_published_uses_the_year_when_no_seed_is_set(self):
        calendar = AdventCalendar.objects.create(year=2027, is_published=True, **self.settings)
        calendar.refresh_from_db()
        self.assertEqual(calendar.board_design["seed"], 2027)
        self.assertEqual(len(calendar.board_design["cells"]), 24)

    def test_bulk_publication_and_unfrozen_inserts_are_rejected(self):
        calendar = AdventCalendar.objects.create(year=2026, **self.settings)
        calendar.is_published = True
        with self.assertRaises(ValueError):
            AdventCalendar.objects.filter(pk=calendar.pk).update(is_published=True)
        with self.assertRaises(ValueError):
            AdventCalendar.objects.bulk_update([calendar], ["is_published"])
        with self.assertRaises(ValueError):
            AdventCalendar.objects.bulk_create([
                AdventCalendar(year=2027, is_published=True, **self.settings)
            ])
        with self.assertRaises(ValueError):
            AdventCalendar.objects.bulk_create(
                [AdventCalendar(year=2026, **self.settings)],
                update_conflicts=True,
                update_fields=["board_design"],
                unique_fields=["year"],
            )
        with self.assertRaises(IntegrityError), transaction.atomic():
            calendar.save_base(raw=True, update_fields=["is_published"])
        calendar.refresh_from_db()
        self.assertFalse(calendar.is_published)
        self.assertIsNone(calendar.board_design)

    def test_admin_can_publish_and_create_the_24_days(self):
        organizer = get_user_model().objects.create_superuser(
            email="organizer@example.test", nickname="Organisateur",
        )
        self.client.force_login(organizer)
        start = timezone.localtime(self.settings["starts_at"])
        end = timezone.localtime(self.settings["ends_at"])
        response = self.client.post(reverse("admin:games_adventcalendar_add"), {
            "year": 2026,
            "title": "Édition publiée",
            "starts_at_0": start.date().isoformat(),
            "starts_at_1": start.strftime("%H:%M:%S"),
            "ends_at_0": end.date().isoformat(),
            "ends_at_1": end.strftime("%H:%M:%S"),
            "layout_seed": 42,
            "is_published": "on",
            "days-TOTAL_FORMS": "0",
            "days-INITIAL_FORMS": "0",
        })
        if response.status_code == 200:
            self.fail(f"Erreur du formulaire admin : {response.context['adminform'].form.errors}")
        self.assertEqual(response.status_code, 302)
        calendar = AdventCalendar.objects.get(year=2026)
        self.assertEqual(calendar.board_design["seed"], 42)
        self.assertEqual(calendar.days.count(), 24)


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class PlayerJourneyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.now = timezone.now().replace(microsecond=0)
        user_model = get_user_model()
        cls.player = user_model.objects.create_user(email="member@example.test", nickname="Membre")
        cls.other = user_model.objects.create_user(email="other@example.test", nickname="Autre")
        cls.staff = user_model.objects.create_user(
            email="staff@example.test", nickname="Organisateur", is_staff=True,
        )
        cls.calendar = AdventCalendar.objects.create(
            year=2027,
            title="Édition publiée",
            description="Bienvenue dans cette édition.",
            starts_at=cls.now - timedelta(days=2),
            ends_at=cls.now + timedelta(days=3),
            is_published=True,
            registration_enabled=True,
        )
        cls.membership = PlayerSeason.objects.create(user=cls.player, calendar=cls.calendar)
        cls.draft = AdventCalendar.objects.create(year=2028, title="Édition confidentielle")
        cls.archive = AdventCalendar.objects.create(
            year=2026,
            title="Édition archivée",
            starts_at=cls.now - timedelta(days=20),
            ends_at=cls.now - timedelta(days=3),
            is_published=True,
            is_finalized=True,
        )
        PlayerSeason.objects.create(user=cls.player, calendar=cls.archive)
        cls.open_day = cls.make_day(cls.calendar, 1, -1, 1)
        cls.future_day = cls.make_day(cls.calendar, 2, 1, 2)
        cls.closed_day = cls.make_day(cls.calendar, 3, -2, -1)
        cls.draft_day = cls.make_day(cls.calendar, 4, -1, 1, published=False)
        cls.archive_day = cls.make_day(cls.archive, 1, -17, -4)
        cls.choice_day = cls.make_day(
            cls.calendar, 5, -1, 1, question_type=AdventDay.QuestionType.MULTIPLE,
        )
        for index, (text, is_correct) in enumerate(
            (("Première", True), ("Deuxième", False), ("Troisième", True)), start=1,
        ):
            AnswerChoice.objects.create(
                day=cls.choice_day, text=text, position=index, is_correct=is_correct,
            )

    @classmethod
    def make_day(cls, calendar, number, start_days, end_days, *, published=True, **kwargs):
        day = AdventDay.objects.create(
            calendar=calendar,
            day_number=number,
            title=f"Énigme {number}",
            description="Une consigne visible",
            starts_at=cls.now + timedelta(days=start_days),
            ends_at=cls.now + timedelta(days=end_days),
            is_published=published,
            expected_answer="Réponse confidentielle",
            answer_explanation="Explication confidentielle",
            grading_notes="Barème strictement privé",
            **kwargs,
        )
        day.image.save("enigme.png", ContentFile(b"image de test"))
        return day

    def calendar_url(self, calendar=None):
        return reverse("games:player_calendar", args=[(calendar or self.calendar).year])

    def join_url(self, calendar=None):
        return reverse("games:join_edition", args=[(calendar or self.calendar).year])

    def day_url(self, day, *, image=False):
        view = "games:day_image" if image else "games:day_detail"
        return reverse(view, args=[day.calendar.year, day.day_number])

    def test_join_requires_post_and_csrf_and_is_idempotent(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.other)
        self.assertEqual(client.get(self.join_url()).status_code, 405)
        self.assertEqual(client.post(self.join_url()).status_code, 403)
        self.assertFalse(PlayerSeason.objects.filter(user=self.other).exists())

        home = client.get(reverse("home"))
        self.assertContains(home, self.join_url())
        token = client.cookies["csrftoken"].value
        for _ in range(2):
            self.assertRedirects(
                client.post(self.join_url(), {"csrfmiddlewaretoken": token}),
                self.calendar_url(),
            )
        self.assertEqual(PlayerSeason.objects.filter(user=self.other, calendar=self.calendar).count(), 1)

    def test_join_respects_closed_unpublished_inactive_and_late_membership(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(self.join_url(self.draft)).status_code, 404)
        self.assertEqual(self.client.post(self.join_url(self.archive)).status_code, 403)
        with patch("games.models.timezone.now", return_value=self.calendar.ends_at):
            self.assertEqual(self.client.post(self.join_url()).status_code, 403)
        self.calendar.registration_enabled = False
        self.calendar.save(update_fields=["registration_enabled"])
        self.assertEqual(self.client.post(self.join_url()).status_code, 403)
        self.assertFalse(PlayerSeason.objects.filter(user=self.other).exists())

        PlayerSeason.objects.filter(pk=self.membership.pk).update(is_active=False)
        self.client.force_login(self.player)
        self.assertEqual(self.client.post(self.join_url()).status_code, 403)
        self.membership.refresh_from_db()
        self.assertFalse(self.membership.is_active)

    def test_calendar_and_direct_routes_require_active_membership(self):
        urls = [
            self.calendar_url(), self.day_url(self.open_day), self.day_url(self.open_day, image=True),
        ]
        for url in urls:
            self.assertRedirects(
                self.client.get(url), f"{reverse('login')}?next={url}",
                fetch_redirect_response=False,
            )
        self.assertEqual(self.client.post(self.join_url()).status_code, 302)
        self.client.force_login(self.other)
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 404)

        PlayerSeason.objects.filter(pk=self.membership.pk).update(is_active=False)
        self.client.force_login(self.player)
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_player_board_exposes_only_open_puzzles_and_closed_solutions(self):
        self.client.force_login(self.player)
        with patch("games.models.generate_calendar_layout") as generate:
            response = self.client.get(self.calendar_url())
            generate.assert_not_called()
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="house-scenery"')
        self.assertContains(response, 'class="studio-new-svg"', count=24)
        self.assertNotContains(response, "advent-frame--vintage")
        self.assertContains(response, "Bienvenue dans cette édition.")
        self.assertNotContains(response, "Toutes les éditions")
        self.assertNotContains(response, "Classement de l’édition")
        cells = {cell["day_number"]: cell for cell in response.context["cells"]}
        for day, state, url in (
            (self.open_day, "open", self.day_url(self.open_day)),
            (self.future_day, "locked", ""),
            (self.closed_day, "closed", self.day_url(self.closed_day) + "#solution"),
            (self.draft_day, "unpublished", ""),
        ):
            self.assertEqual(cells[day.day_number]["state"], state)
            self.assertEqual(cells[day.day_number]["url"], url)
            self.assertContains(response, f'data-state="{state}"')
        self.assertContains(response, f'href="{self.day_url(self.closed_day)}#solution"')
        self.assertNotContains(response, self.day_url(self.future_day))
        self.assertNotContains(response, "Réponse confidentielle")
        self.assertNotContains(response, "Prévisualisation administrateur")

    def test_puzzle_and_image_access_at_opening_and_closure(self):
        self.client.force_login(self.player)
        day_url = self.day_url(self.open_day)
        image_url = self.day_url(self.open_day, image=True)
        with patch("games.models.timezone.now", return_value=self.open_day.starts_at - timedelta(seconds=1)):
            self.assertEqual(self.client.get(day_url).status_code, 404)
            self.assertEqual(self.client.get(image_url).status_code, 404)
        with patch("games.models.timezone.now", return_value=self.open_day.starts_at):
            response = self.client.get(day_url)
            self.assertContains(response, "Une consigne visible")
            self.assertContains(response, f'src="{image_url}"')
            self.assertNotContains(response, "Réponse confidentielle")
            self.assertNotContains(response, "Explication confidentielle")
            self.assertNotContains(response, "Barème strictement privé")
            self.assertContains(response, 'datetime="')
            image = self.client.get(image_url)
            self.assertEqual(b"".join(image.streaming_content), b"image de test")
            self.assertEqual(image["Content-Type"], "image/png")
            self.assertIn("no-store", image["Cache-Control"])
            image.close()
        with patch("games.models.timezone.now", return_value=self.open_day.ends_at):
            response = self.client.get(day_url)
            self.assertContains(response, 'id="solution"')
            self.assertContains(response, "Réponse confidentielle")
            self.assertContains(response, "Explication confidentielle")
            self.assertNotContains(response, "Barème strictement privé")
            self.assertEqual(self.client.post(day_url, {"answer": "test"}).status_code, 405)

    def test_unpublished_content_files_and_staff_permissions(self):
        self.client.force_login(self.player)
        self.assertEqual(self.client.get(self.day_url(self.draft_day)).status_code, 404)
        self.assertEqual(self.client.get(self.day_url(self.draft_day, image=True)).status_code, 404)
        with self.settings(DEBUG=True):
            self.assertEqual(self.client.get(f"/media/{self.open_day.image.name}").status_code, 404)
        self.calendar.is_published = False
        self.calendar.save(update_fields=["is_published"])
        self.assertEqual(self.client.get(self.calendar_url()).status_code, 404)
        self.assertEqual(self.client.get(self.day_url(self.open_day, image=True)).status_code, 404)

        self.client.force_login(self.staff)
        protected_url = self.day_url(self.draft_day, image=True)
        self.assertEqual(self.client.get(protected_url).status_code, 404)
        self.staff.user_permissions.add(Permission.objects.get(
            content_type__app_label="games", codename="view_adventday",
        ))
        self.assertEqual(self.client.get(protected_url).status_code, 200)
        admin = self.client.get(reverse("admin:games_adventday_change", args=[self.draft_day.pk]))
        self.assertContains(admin, protected_url)
        self.assertNotContains(admin, "/media/")

    def test_choice_correctness_is_disclosed_only_after_closure(self):
        self.client.force_login(self.player)
        url = self.day_url(self.choice_day)
        response = self.client.get(url)
        self.assertEqual(response.context["choices"], ["Première", "Deuxième", "Troisième"])
        self.assertIsNone(response.context["solution"])
        self.assertNotContains(response, "is_correct")
        self.assertNotContains(response, "Explication confidentielle")
        self.assertNotContains(response, "Barème strictement privé")
        with patch("games.models.timezone.now", return_value=self.choice_day.ends_at):
            response = self.client.get(url)
            self.assertEqual(response.context["solution"]["correct_choices"], ["Première", "Troisième"])
            self.assertNotContains(response, "Deuxième")
            self.assertContains(response, "Explication confidentielle")
            self.assertNotContains(response, "Barème strictement privé")

    def test_previous_editions_are_readable_by_their_members(self):
        self.client.force_login(self.player)
        self.assertRedirects(self.client.get(reverse("home")), self.calendar_url())
        archives = self.client.get(reverse("archives"))
        self.assertContains(archives, "Édition archivée")
        self.assertContains(archives, self.calendar_url(self.archive))
        self.assertNotContains(archives, "Édition publiée")
        self.assertNotContains(archives, "Édition confidentielle")
        archived_board = self.client.get(self.calendar_url(self.archive))
        self.assertContains(archived_board, 'class="house-scenery"')
        self.assertContains(archived_board, 'class="studio-new-svg"', count=24)
        self.assertEqual(len(archived_board.context["cells"]), 24)
        self.assertContains(self.client.get(self.day_url(self.archive_day)), "Réponse confidentielle")
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(reverse("archives")), "Édition archivée")
        self.assertEqual(self.client.get(self.calendar_url(self.archive)).status_code, 404)
        self.assertEqual(self.client.get(self.day_url(self.archive_day)).status_code, 404)

    def test_staff_preview_is_still_available_and_separate_from_the_player_board(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("games:calendar_preview"), {"seed": 42})
        self.assertContains(response, "Prévisualisation administrateur")
        self.assertContains(response, "Générer un calendrier")
        self.assertContains(response, 'class="advent-frame advent-frame--vintage"')
        self.assertNotContains(response, "advent-page--player")
        self.assertEqual(response.context["seed"], 42)
        self.assertEqual(len(response.context["cells"]), 24)
        self.assertNotContains(response, "data-state=")
        self.assertEqual(self.client.get(self.calendar_url()).status_code, 404)
