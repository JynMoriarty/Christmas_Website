from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.staticfiles import finders
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .figure_visibility import FigureState, effective_figure_state
from .models import AdventCalendar, AdventDay, PlayerSeason, StoryFigureVisibility


class FigureVisibilityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.now = timezone.now().replace(microsecond=0)
        cls.calendar = cls.make_calendar(2026)
        users = get_user_model()
        cls.player = users.objects.create_user(email="visibility-player@example.test", nickname="Joueur")
        cls.staff = users.objects.create_user(email="visibility-staff@example.test", nickname="Staff", is_staff=True)
        cls.viewer = users.objects.create_user(email="visibility-viewer@example.test", nickname="Lecture", is_staff=True)
        cls.editor = users.objects.create_user(email="visibility-editor@example.test", nickname="Gestion", is_staff=True)
        cls.inactive = users.objects.create_user(
            email="visibility-inactive@example.test", nickname="Inactif", is_staff=True, is_active=False,
        )
        view_perm = Permission.objects.get(codename="view_storyfigurevisibility")
        cls.viewer.user_permissions.add(view_perm)
        cls.inactive.user_permissions.add(view_perm)
        cls.editor.user_permissions.add(Permission.objects.get(codename="change_storyfigurevisibility"))
        PlayerSeason.objects.create(calendar=cls.calendar, user=cls.player)
        AdventDay.objects.create(
            calendar=cls.calendar, day_number=1, title="Énigme de test", description="Consigne",
            starts_at=cls.now - timedelta(days=1), ends_at=cls.now + timedelta(days=1), is_published=True,
        )

    @classmethod
    def make_calendar(cls, year, **overrides):
        return AdventCalendar.objects.create(year=year, **{
            "title": f"Édition {year}", "is_published": True,
            "starts_at": cls.now - timedelta(days=2), "ends_at": cls.now + timedelta(days=4),
            **overrides,
        })

    def setUp(self):
        self.public = Client()
        self.player_client = Client()
        self.player_client.force_login(self.player)
        self.admin_url = reverse("admin:games_adventcalendar_figure_visibility")
        self.edition_url = f"{self.admin_url}?calendar={self.calendar.pk}"
        self.calendar_url = reverse("games:player_calendar", args=[self.calendar.year])
        self.gallery_url = reverse("games:artwork_studio_figures")

    def assert_no_clue(self, response):
        self.assertEqual(response.status_code, 200)
        for marker in ('class="scene-figure"', 'scene-letter', 'scene-figure-', 'aria-label="Lettre ', 'data-elf-slot', 'elf_01.svg'):
            self.assertNotContains(response, marker)

    def test_default_hidden_on_all_player_and_public_pages_even_with_query_parameters(self):
        self.assertEqual(StoryFigureVisibility().mode, StoryFigureVisibility.Mode.HIDDEN)
        self.assertFalse(StoryFigureVisibility.objects.exists())
        query = {"artwork": "artistic", "preview": "1", "show_story_figures": "true", "visibility": "visible"}
        for route in ("login", "register", "terms"):
            with self.subTest(route=route):
                response = self.public.get(reverse(route), query)
                self.assert_no_clue(response)
                self.assertIn("no-store", response.headers["Cache-Control"])
        year = self.calendar.year
        pages = (self.calendar_url, reverse("games:day_detail", args=[year, 1]), reverse("games:leaderboard", args=[year]),
                 reverse("games:trophy_gallery", args=[year]), reverse("shop:catalog", args=[year]), reverse("archives"))
        for url in pages:
            with self.subTest(url=url):
                response = self.player_client.get(url, query)
                self.assert_no_clue(response)
                self.assertIn("no-store", response.headers["Cache-Control"])
        for path in ("elf_01.svg", "components/elves/elf_01.svg", "images/elves/elf_01.svg"):
            self.assertIsNone(finders.find(path))
            self.assertEqual(self.public.get(f"/static/{path}").status_code, 404)

    def test_manual_confirmation_reveals_and_hides_without_touching_board(self):
        self.client.force_login(self.editor)
        initial = self.client.get(self.edition_url)
        self.assertContains(initial, "Masqués par la configuration")
        self.assertContains(initial, "Afficher immédiatement")
        before = self.player_client.get(self.calendar_url)
        self.assertContains(before, 'class="studio-new-svg"', count=24)
        self.assertContains(before, 'class="house-scenery"')
        for action, mode, count in (("show", "visible", 5), ("hide", "hidden", 0)):
            with self.subTest(action=action):
                confirmation = self.client.post(self.edition_url, {"action": action})
                self.assertContains(confirmation, "Confirmer la modification")
                self.assertEqual(StoryFigureVisibility.objects.filter(mode=mode).count(), 0)
                self.assertRedirects(self.client.post(self.edition_url, {
                    "action": "confirm", "confirmation": confirmation.context["token"],
                }), self.edition_url)
                self.assertEqual(StoryFigureVisibility.objects.get(calendar=self.calendar).mode, mode)
                after = self.player_client.get(self.calendar_url, {"artwork": "artistic"})
                self.assertContains(after, 'class="scene-figure"', count=count)
                self.assertContains(after, 'class="studio-new-svg"', count=24)
                self.assertContains(after, 'class="house-scenery"')
                self.assertEqual(after.context["cells"], before.context["cells"])
                self.assertContains(after, 'class="calendar-cell"', count=24)
                self.assertContains(after, reverse("games:day_detail", args=[self.calendar.year, 1]))
                self.assertContains(after, "js/calendar-opening.js")
                self.assertContains(self.public.get(reverse("login")), 'class="scene-figure"', count=int(count > 0))
        self.client.logout()
        self.calendar.refresh_from_db()
        self.assertEqual(self.calendar.board_design, before.context["calendar"].board_design)
        self.assertEqual(self.calendar.figure_visibility.mode, StoryFigureVisibility.Mode.HIDDEN)

    def test_scheduled_reveal_uses_inclusive_instant_and_stops_at_the_end(self):
        reveal = self.now + timedelta(hours=1)
        StoryFigureVisibility.objects.create(calendar=self.calendar, mode="scheduled", reveal_at=reveal)
        for instant, state in (
            (reveal - timedelta(microseconds=1), FigureState.WAITING),
            (reveal, FigureState.VISIBLE),
            (reveal + timedelta(seconds=1), FigureState.VISIBLE),
            (self.calendar.ends_at, FigureState.ENDED),
        ):
            with self.subTest(instant=instant), patch("django.utils.timezone.now", return_value=instant):
                self.assertEqual(effective_figure_state(self.calendar), state)
                active = state == FigureState.VISIBLE
                self.assertContains(self.player_client.get(self.calendar_url), 'class="scene-figure"', count=5 if active else 0)
                self.assertContains(self.public.get(reverse("terms")), 'class="scene-figure"', count=int(active))

    def test_admin_uses_vancouver_dates_and_validates_schedule(self):
        self.client.force_login(self.editor)
        for value in ("", "2025-03-09T02:30", "2025-11-02T01:30"):
            with self.subTest(value=value):
                invalid = self.client.post(self.edition_url, {"action": "save", "mode": "scheduled", "reveal_at": value})
                self.assertIn("reveal_at", invalid.context["form"].errors)
                self.assertFalse(StoryFigureVisibility.objects.exists())

        with timezone.override("UTC"):
            confirmation = self.client.post(self.edition_url, {
                "action": "save", "mode": "scheduled", "reveal_at": "2026-12-13T07:15:30",
            })
            self.assertContains(confirmation, "America/Vancouver")
            self.assertRedirects(self.client.post(self.edition_url, {
                "action": "confirm", "confirmation": confirmation.context["token"],
            }), self.edition_url)
            self.assertContains(self.client.get(self.edition_url), 'value="2026-12-13T07:15:30"')
        config = StoryFigureVisibility.objects.get(calendar=self.calendar)
        local = datetime(2026, 12, 13, 7, 15, 30, tzinfo=ZoneInfo("America/Vancouver"))
        self.assertEqual(config.reveal_at, local.astimezone(UTC))

    def test_editions_are_isolated_and_unscoped_pages_use_the_latest_running_edition(self):
        other = self.make_calendar(2027)
        PlayerSeason.objects.create(calendar=other, user=self.player)
        StoryFigureVisibility.objects.create(calendar=self.calendar, mode="visible")
        self.assertContains(self.player_client.get(self.calendar_url), 'class="scene-figure"', count=5)
        self.assert_no_clue(self.player_client.get(reverse("games:player_calendar", args=[other.year])))
        self.assert_no_clue(self.player_client.get(reverse("games:leaderboard", args=[other.year])))
        self.assert_no_clue(self.public.get(reverse("register"), {"edition": self.calendar.year}))
        self.assert_no_clue(self.player_client.get(reverse("archives"), {"edition": self.calendar.year}))
        self.assertFalse(StoryFigureVisibility.objects.filter(calendar=other).exists())

        other.is_finalized = True
        other.save(update_fields=["is_finalized"])
        self.assertContains(self.public.get(reverse("register")), 'class="scene-figure"', count=1)
        self.calendar.is_finalized = True
        self.calendar.save(update_fields=["is_finalized"])
        self.assertEqual(effective_figure_state(self.calendar), FigureState.FINALIZED)
        self.assert_no_clue(self.public.get(reverse("register")))
        self.assert_no_clue(self.player_client.get(self.calendar_url))

    def test_future_and_draft_editions_cannot_reveal_clues_early(self):
        future = self.make_calendar(2027, starts_at=self.now + timedelta(days=1))
        draft = self.make_calendar(2028, is_published=False)
        for edition, state in ((future, FigureState.UPCOMING), (draft, FigureState.DRAFT)):
            StoryFigureVisibility.objects.create(calendar=edition, mode="visible")
            self.assertEqual(effective_figure_state(edition), state)
        PlayerSeason.objects.create(calendar=future, user=self.player)
        self.assert_no_clue(self.player_client.get(reverse("games:player_calendar", args=[future.year])))
        self.assert_no_clue(self.public.get(reverse("login")))

    def test_administration_and_preview_require_permissions_and_do_not_change_visibility(self):
        self.assertEqual(self.public.get(self.admin_url).status_code, 302)
        self.assertEqual(self.player_client.get(self.gallery_url).status_code, 302)
        house_url = reverse("games:artwork_studio_house")
        for user, status in ((self.staff, 403), (self.inactive, 302)):
            with self.subTest(user=user.nickname):
                self.client.force_login(user)
                self.assertEqual(self.client.get(self.admin_url).status_code, status)
                self.assertEqual(self.client.get(self.gallery_url).status_code, status)
        self.client.force_login(self.staff)
        self.assert_no_clue(self.client.get(house_url, {"show_story_figures": "true"}))
        self.assertNotContains(self.client.get(reverse("games:artwork_studio")), self.gallery_url)
        self.client.force_login(self.viewer)
        self.assertContains(self.client.get(self.edition_url), "Prévisualiser les personnages")
        self.assertNotContains(self.client.get(self.edition_url), "Afficher immédiatement")
        self.assertEqual(self.client.post(self.edition_url, {"action": "show"}).status_code, 403)
        self.assertContains(self.client.get(self.gallery_url), 'class="scene-figure"', count=13)
        self.assertContains(self.client.get(house_url), 'class="scene-figure"', count=5)
        self.assertFalse(StoryFigureVisibility.objects.exists())
        self.assert_no_clue(self.public.get(reverse("terms")))

    def test_confirmation_requires_csrf_and_is_bound_to_the_edition(self):
        other = self.make_calendar(2027)
        secured = Client(enforce_csrf_checks=True)
        secured.force_login(self.editor)
        self.assertEqual(secured.get(self.edition_url).status_code, 200)
        self.assertEqual(secured.post(self.edition_url, {"action": "show"}).status_code, 403)
        token = secured.cookies["csrftoken"].value
        response = secured.post(self.edition_url, {"action": "show"}, headers={"X-CSRFToken": token})
        other_url = f"{self.admin_url}?calendar={other.pk}"
        self.assertEqual(secured.post(other_url, {
            "action": "confirm", "confirmation": response.context["token"],
        }, headers={"X-CSRFToken": token}).status_code, 400)
        self.assertEqual(secured.post(self.edition_url, {"action": "confirm"}, headers={"X-CSRFToken": token}).status_code, 400)
        self.assertFalse(StoryFigureVisibility.objects.exists())
