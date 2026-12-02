from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone

from games.models import AdventCalendar, PlayerSeason


class PlayerNavigationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        now = timezone.now()
        cls.current = AdventCalendar.objects.create(
            year=2027, title="Édition actuelle", is_published=True, registration_enabled=True,
            starts_at=now - timedelta(days=2), ends_at=now + timedelta(days=2),
        )
        cls.archive = AdventCalendar.objects.create(
            year=2026, title="Édition archivée", is_published=True,
            starts_at=now - timedelta(days=6), ends_at=now - timedelta(days=3),
        )
        users = get_user_model().objects
        cls.player = users.create_user(email="joueur@example.test", nickname="Lutin")
        cls.new_player = users.create_user(email="nouveau@example.test", nickname="Nouveau")
        cls.staff = users.create_user(email="admin@example.test", nickname="Administration", is_staff=True)
        for edition in (cls.current, cls.archive):
            PlayerSeason.objects.create(user=cls.player, calendar=edition)

    def test_visitor_public_navigation_and_authentication_favicon(self):
        page = self.client.get("/page-absente/")
        self.assertContains(page, '<a href="/login/">Connexion</a>', status_code=404, html=True)
        self.assertContains(page, '<a href="/register/">Inscription</a>', status_code=404, html=True)
        self.assertContains(page, reverse("terms"), status_code=404)
        self.assertNotContains(page, reverse("admin:index"), status_code=404)
        for route in ("login", "register", "terms"):
            response = self.client.get(reverse(route))
            self.assertContains(response, static("images/branding/favicon.svg"))
            self.assertNotContains(response, 'class="site-header"')

    def test_current_and_archived_editions_keep_their_navigation_context(self):
        self.client.force_login(self.player)
        self.assertRedirects(self.client.get(reverse("home")), reverse("games:player_calendar", args=[2027]))
        for edition in (self.current, self.archive):
            with self.subTest(year=edition.year):
                calendar = reverse("games:player_calendar", args=[edition.year])
                ranking = reverse("games:leaderboard", args=[edition.year])
                board = self.client.get(calendar)
                self.assertContains(board, f'<a href="{calendar}" aria-current="page">Calendrier</a>', html=True)
                self.assertContains(board, f'<a href="{ranking}">Classement</a>', html=True)
                standings = self.client.get(ranking)
                self.assertContains(standings, f'<a href="{ranking}" aria-current="page">Classement</a>', html=True)
                self.assertContains(standings, f'<a href="{calendar}">Calendrier</a>', html=True)
                saved_board = AdventCalendar.objects.get(pk=edition.pk).board_design
                self.assertEqual(saved_board, edition.board_design)
                self.assertEqual(len(board.context["cells"]), 24)
        archives = self.client.get(reverse("archives"))
        self.assertContains(archives, '<a href="/archives/" aria-current="page">Archives</a>', html=True)
        self.assertContains(archives, reverse("games:player_calendar", args=[self.archive.year]))
        self.assertNotContains(archives, reverse("admin:index"))

    def test_player_without_participation_gets_join_page_without_ranking_link(self):
        self.client.force_login(self.new_player)
        home = self.client.get(reverse("home"))
        self.assertContains(home, '<a href="/" aria-current="page">Calendrier</a>', html=True)
        self.assertContains(home, "Rejoindre l’édition")
        self.assertNotContains(home, reverse("games:leaderboard", args=[self.current.year]))

    def test_staff_can_access_admin_and_logout_requires_post_with_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        home = client.get(reverse("home"))
        self.assertContains(home, f'<a href="{reverse("admin:index")}">Administration</a>', html=True)
        admin = client.get(reverse("admin:index"))
        self.assertContains(admin, static("images/branding/favicon.svg"))
        self.assertContains(admin, static("images/branding/logo.svg"))
        self.assertContains(admin, "AF CHRISTMAS GAMES")
        logout = reverse("logout")
        self.assertEqual(client.get(logout).status_code, 405)
        self.assertEqual(client.post(logout).status_code, 403)
        self.assertRedirects(client.post(logout, {
            "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
        }), reverse("login"))
