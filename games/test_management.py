import re
from datetime import datetime, timedelta, timezone as datetime_timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from scoring.models import ManualBonus, Submission
from scoring.services import grade_submission, submit_answer

from .design.generator import generate_calendar_design
from .layout import generate_calendar_layout
from .models import AdventCalendar, AdventDay, PlayerSeason


class ManagementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        now = timezone.now().replace(microsecond=0)
        cls.now = now
        users = get_user_model().objects
        cls.superuser = users.create_superuser(email="admin@example.test", nickname="Organisateur")
        cls.staff = users.create_user(email="staff@example.test", nickname="Équipe", is_staff=True)
        cls.player = users.create_user(email="player@example.test", nickname="Participant")
        cls.calendar = AdventCalendar.objects.create(
            year=2026, title="Avent", is_published=True,
            starts_at=now - timedelta(days=4), ends_at=now + timedelta(days=4),
        )
        cls.membership = PlayerSeason.objects.create(user=cls.player, calendar=cls.calendar)
        days = AdventDay.objects.bulk_create([
            AdventDay(calendar=cls.calendar, day_number=number) for number in range(1, 25)
        ])
        cls.open_day, cls.draft, cls.future, cls.closed, cls.neutral, cls.neutral_two = days[:6]
        for day, start, end in (
            (cls.open_day, -1, 2), (cls.future, 1, 2), (cls.closed, -3, -2),
        ):
            day.title = "Énigme avec dates"
            day.expected_answer = "Solution protégée"
            day.starts_at = now + timedelta(days=start)
            day.ends_at = now + timedelta(days=end)
            day.is_published = True
            day.save()
        cls.draft.title = "Brouillon confidentiel"
        cls.draft.save(update_fields=["title"])
        for day in (cls.neutral, cls.neutral_two):
            day.is_neutralized = True
            day.save(update_fields=["is_neutralized"])

    def board_url(self):
        return reverse("admin:games_adventcalendar_board", args=[self.calendar.pk])

    def member_url(self):
        return reverse("admin:games_playerseason_change", args=[self.membership.pk])

    def bonus_url(self):
        return reverse("admin:games_playerseason_bonus", args=[self.membership.pk])

    def grant_permission(self, *codenames):
        self.staff.user_permissions.add(*Permission.objects.filter(codename__in=codenames))

    def test_management_board_uses_frozen_layout_and_links_all_days_for_staff(self):
        self.client.force_login(self.superuser)
        self.assertContains(self.client.get(reverse(
            "admin:games_adventcalendar_change", args=[self.calendar.pk],
        )), "Ouvrir le calendrier de gestion")
        with patch("games.admin.generate_calendar_layout") as generate:
            response = self.client.get(self.board_url(), {"seed": 42})
            generate.assert_not_called()
        self.assertContains(response, 'class="cell-management-state"', count=24)
        self.assertNotContains(response, "advent-frame--vintage")
        self.assertEqual(len(response.context["cells"]), 24)
        self.assertEqual(response.context["neutralized_count"], 2)
        self.assertEqual(response.context["playable_count"], 22)
        self.assertEqual(response.context["configured_count"], 4)
        self.assertEqual(
            {cell["state"] for cell in response.context["cells"]},
            {"open", "published", "closed", "draft", "neutralized", "unconfigured"},
        )
        for rendered, frozen in zip(response.context["cells"], self.calendar.board_design["cells"]):
            self.assertEqual(rendered["geometry"], frozen["geometry"])
            self.assertEqual(rendered["theme"], frozen["theme"])
        links = re.findall(
            r'<a\s+class="calendar-cell"\s+data-day="(\d+)"[^>]*\bhref="([^"]+)"',
            response.content.decode(),
        )
        expected = {
            str(day.day_number): reverse("admin:games_adventday_change", args=[day.pk])
            for day in self.calendar.days.all()
        }
        self.assertEqual(len(links), 24)
        self.assertEqual(dict(links), expected)
        for number, url in links:
            with self.subTest(day=number):
                editor = self.client.get(url)
                self.assertContains(editor, self.board_url())
                self.assertTrue(editor.context["has_change_permission"])
                self.assertEqual(editor.context["original"].day_number, int(number))
                self.assertEqual(editor.context["original"].calendar_id, self.calendar.pk)

    def test_administrator_can_find_board_from_sidebar_list_and_edition(self):
        self.client.force_login(self.superuser)
        edition_list = reverse("admin:games_adventcalendar_changelist")
        navigation = self.client.get(reverse("admin:index"))
        self.assertContains(navigation, "Calendriers des éditions")
        self.assertContains(navigation, f'href="{edition_list}"')
        self.assertContains(navigation, "Aperçu graphique par graine")
        for url in (
            edition_list,
            reverse("admin:games_adventcalendar_change", args=[self.calendar.pk]),
        ):
            response = self.client.get(url)
            self.assertContains(response, f'href="{self.board_url()}"')
            self.assertContains(response, "Ouvrir le calendrier de gestion")

    def test_management_board_uses_latest_saved_draft_seed(self):
        self.client.force_login(self.superuser)
        self.assertEqual(self.client.post(reverse("admin:games_adventcalendar_add"), {
            "year": 2027, "title": "Édition brouillon", "layout_seed": 42,
            "days-TOTAL_FORMS": 0, "days-INITIAL_FORMS": 0,
        }).status_code, 302)
        draft = AdventCalendar.objects.get(year=2027)
        board_url = reverse("admin:games_adventcalendar_board", args=[draft.pk])
        for seed in (42, 2412):
            draft.layout_seed = seed
            draft.save(update_fields=["layout_seed"])
            expected = generate_calendar_design(generate_calendar_layout(seed=seed))["cells"]
            response = self.client.get(board_url, {"seed": 2026})
            self.assertContains(response, 'class="calendar-cell"', count=24)
            cells = response.context["cells"]
            self.assertEqual([cell["geometry"] for cell in cells], [cell["geometry"] for cell in expected])
            self.assertTrue(all(cell["url"] for cell in cells))
        draft.refresh_from_db()
        self.assertIsNone(draft.board_design)

    def test_save_and_return_stays_on_form_if_invalid_and_returns_to_same_edition_after_save(self):
        self.client.force_login(self.superuser)
        day_url = reverse("admin:games_adventday_change", args=[self.draft.pk])
        editor = self.client.get(day_url)
        self.assertContains(editor, 'name="is_neutralized"')
        self.assertContains(editor, "Enregistrer et revenir au calendrier")
        payload = {
            "title": "Énigme modifiée", "question_type": "text", "points": 10,
            "is_neutralized": "on", "choices-TOTAL_FORMS": 0, "choices-INITIAL_FORMS": 0,
            "_save_and_return_to_board": "",
        }
        invalid = self.client.post(day_url, {**payload, "points": -1})
        self.assertContains(invalid, "Enregistrer et revenir au calendrier")
        self.assertIn("points", invalid.context["adminform"].form.errors)
        self.draft.refresh_from_db()
        self.assertNotEqual(self.draft.title, payload["title"])
        self.assertRedirects(self.client.post(day_url, payload), self.board_url())
        self.draft.refresh_from_db()
        self.assertTrue(self.draft.is_neutralized)
        self.assertEqual(self.draft.title, payload["title"])

    def test_management_and_participant_routes_enforce_per_model_permissions(self):
        self.client.force_login(self.player)
        self.assertEqual(self.client.get(self.board_url()).status_code, 302)
        self.assertEqual(self.client.get(self.member_url()).status_code, 302)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.board_url()).status_code, 403)
        self.assertEqual(self.client.get(self.member_url()).status_code, 403)
        self.grant_permission("view_adventcalendar", "view_playerseason")
        board = self.client.get(self.board_url())
        self.assertEqual(board.status_code, 200)
        self.assertTrue(all(not cell["url"] for cell in board.context["cells"]))
        day_url = reverse("admin:games_adventday_change", args=[self.draft.pk])
        self.assertEqual(self.client.get(day_url).status_code, 403)
        self.grant_permission("view_adventday")
        self.assertContains(self.client.get(self.board_url()), f'href="{day_url}"')
        self.assertNotContains(self.client.get(day_url), 'name="_save_and_return_to_board"')
        submission, _ = submit_answer(user=self.player, day=self.open_day, data={"answer": "Réponse privée"})
        profile = self.client.get(self.member_url())
        self.assertNotContains(profile, "Réponse privée")
        self.assertNotContains(profile, reverse("admin:scoring_submission_change", args=[submission.pk]))
        self.assertEqual(self.client.post(self.bonus_url(), {"points": 4, "reason": "Privé"}).status_code, 403)

    def test_neutralized_day_is_inaccessible_and_excluded_from_progress(self):
        self.neutral.is_published = True
        self.neutral.title = "Contenu neutralisé"
        self.neutral.starts_at = self.open_day.starts_at
        self.neutral.ends_at = self.open_day.ends_at
        self.neutral.save()
        self.client.force_login(self.player)
        for name in ("day_detail", "day_image"):
            self.assertEqual(self.client.get(reverse(
                f"games:{name}", args=[2026, self.neutral.day_number],
            )).status_code, 404)
        self.assertEqual(self.client.post(reverse(
            "games:day_answer", args=[2026, self.neutral.day_number],
        ), {"answer": "Accès direct"}).status_code, 404)
        with self.assertRaises(ValidationError):
            submit_answer(user=self.player, day=self.neutral, data={"answer": "Accès direct"})
        self.assertEqual(self.neutral.base_attempts, 0)
        self.assertFalse(self.neutral.can_view_question)
        board = self.client.get(reverse("games:player_calendar", args=[2026]))
        self.assertEqual(len(board.context["cells"]), 24)
        self.assertNotContains(board, "cell-management-state")
        self.assertNotContains(board, "calendar-legend")
        self.assertNotContains(board, "Contenu neutralisé")
        self.assertNotContains(board, self.board_url())
        neutral = next(cell for cell in board.context["cells"] if cell["day_number"] == self.neutral.day_number)
        self.assertEqual((neutral["state"], neutral["url"]), ("neutralized", ""))
        progress = self.client.get(reverse("games:leaderboard", args=[2026]))
        self.assertEqual((progress.context["answered_days"], progress.context["playable_days"]), (0, 22))
        self.neutral.is_neutralized = False
        self.neutral.save(update_fields=["is_neutralized"])
        self.assertEqual(self.client.get(reverse(
            "games:day_detail", args=[2026, self.neutral.day_number],
        )).status_code, 200)

    def test_neutralization_is_blocked_after_submission_and_after_finalization(self):
        submit_answer(user=self.player, day=self.open_day, data={"answer": "Eu une idée"})
        self.open_day.is_neutralized = True
        with self.assertRaisesMessage(ValidationError, "déjà reçu des réponses"):
            self.open_day.save(update_fields=["is_neutralized"])
        with self.assertRaises(ValueError):
            AdventDay.objects.filter(pk=self.open_day.pk).update(is_neutralized=True)
        self.calendar.is_finalized = True
        self.calendar.save(update_fields=["is_finalized"])
        self.neutral.is_neutralized = False
        with self.assertRaisesMessage(ValidationError, "clôturée définitivement"):
            self.neutral.save(update_fields=["is_neutralized"])
        self.client.force_login(self.superuser)
        day_url = reverse("admin:games_adventday_change", args=[self.neutral.pk])
        self.assertEqual(self.client.post(day_url, {"_save_and_return_to_board": ""}).status_code, 403)
        self.assertContains(self.client.get(self.board_url()), f'href="{day_url}"')
        editor = self.client.get(day_url)
        self.assertContains(editor, self.board_url())
        self.assertNotContains(editor, 'name="_save_and_return_to_board"')

    def test_participant_history_progress_and_bonus_form_are_protected(self):
        answer, _ = submit_answer(user=self.player, day=self.open_day, data={"answer": "Réponse test"})
        grade_submission(submission=answer, points=0, comment="Corrigée à zéro", grader=self.superuser)
        self.grant_permission("view_playerseason", "view_submission", "view_manualbonus", "add_manualbonus")
        secure = Client(enforce_csrf_checks=True)
        secure.force_login(self.staff)
        response = secure.get(self.member_url())
        self.assertContains(response, "Réponse test")
        self.assertContains(response, "Corrigée à zéro")
        self.assertContains(response, "1 / 22")
        self.assertContains(response, reverse("admin:scoring_submission_change", args=[answer.pk]))
        self.assertContains(response, self.bonus_url())
        self.assertEqual(secure.get(self.bonus_url()).status_code, 405)
        self.assertEqual(secure.post(self.bonus_url(), {"points": 2, "reason": "Indice"}).status_code, 403)
        post = {"points": 2, "reason": "Indice", "csrfmiddlewaretoken": secure.cookies["csrftoken"].value}
        self.assertRedirects(secure.post(self.bonus_url(), post), self.member_url())
        self.assertEqual(ManualBonus.objects.get().granted_by, self.staff)
        profile = secure.get(self.member_url())
        self.assertContains(profile, "Indice")
        self.assertEqual(profile.context["original"].score, 2)
        self.assertEqual(profile.context["original"].balance, 2)
        self.assertEqual(profile.context["original"].pending_count, 0)
        self.assertContains(secure.get(reverse("admin:games_playerseason_changelist")), self.player.email)

        self.calendar.is_finalized = True
        self.calendar.save(update_fields=["is_finalized"])
        self.assertNotContains(secure.get(self.member_url()), self.bonus_url())
        self.assertEqual(secure.post(self.bonus_url(), post).status_code, 403)
        self.assertEqual(ManualBonus.objects.count(), 1)

    def test_vancouver_dates_preserve_utc_and_allow_a_multiday_question(self):
        zone = ZoneInfo("America/Vancouver")
        opening = datetime(2027, 12, 3, 18, 30, tzinfo=zone)
        closing = datetime(2027, 12, 5, 22, 0, tzinfo=zone)
        calendar = AdventCalendar.objects.create(
            year=2027, title="Avent suivant", is_published=True,
            starts_at=opening - timedelta(days=1), ends_at=closing + timedelta(days=1),
        )
        PlayerSeason.objects.create(calendar=calendar, user=self.player)
        day = AdventDay.objects.create(
            calendar=calendar, day_number=3, title="Énigme sur trois jours", is_published=True,
            starts_at=opening, ends_at=closing, expected_answer="Solution après fermeture",
        )
        day.refresh_from_db()
        self.assertEqual(day.starts_at, opening.astimezone(datetime_timezone.utc))
        self.assertEqual(timezone.get_default_timezone_name(), "America/Vancouver")
        page = reverse("games:day_detail", args=[2027, 3])
        with patch("games.models.timezone.now", return_value=opening - timedelta(seconds=1)):
            self.client.force_login(self.player)
            self.assertEqual(self.client.get(page).status_code, 404)
        with patch("games.models.timezone.now", return_value=opening):
            self.assertContains(self.client.get(page), "heure de Vancouver")
        with patch("games.models.timezone.now", return_value=opening + timedelta(days=1)):
            answer, _ = submit_answer(user=self.player, day=day, data={"answer": "Réponse du samedi"})
        with patch("games.models.timezone.now", return_value=closing):
            self.assertContains(self.client.get(page), "Solution après fermeture")
            self.assertEqual(self.client.post(reverse("games:day_answer", args=[2027, 3])).status_code, 404)
        self.client.force_login(self.superuser)
        editor = self.client.get(reverse("admin:games_adventday_change", args=[day.pk]))
        self.assertContains(editor, "18:30")
        self.assertContains(editor, "22:00")
        membership = self.player.seasons.get(calendar=calendar)
        profile = self.client.get(reverse("admin:games_playerseason_change", args=[membership.pk]))
        self.assertContains(profile, "4 décembre 2027 18:30")
        with patch("games.models.timezone.now", return_value=closing - timedelta(hours=1)):
            grade_submission(submission=answer, points=1, comment="Dimanche soir", grader=self.superuser)
        correction = self.client.get(reverse("admin:scoring_submission_change", args=[answer.pk]))
        self.assertContains(correction, "21:00")
        self.assertTrue(Submission.objects.filter(pk=answer.pk).exists())
