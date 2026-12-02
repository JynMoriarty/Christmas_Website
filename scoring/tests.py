from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from games.models import AdventCalendar, AdventDay, AnswerChoice, PlayerSeason

from .models import AnswerCorrection, ManualBonus, Submission, Trophy, TrophyAward
from .queries import with_scores
from .services import grade_submission, grant_bonus, submit_answer, grant_trophy, revoke_trophy


class ScoringTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.now = timezone.now().replace(microsecond=0)
        users = get_user_model().objects
        cls.player = users.create_user(email="player@example.test", nickname="Joueur")
        cls.second = users.create_user(email="second@example.test", nickname="Deuxième")
        cls.outsider = users.create_user(email="outsider@example.test", nickname="Visiteur")
        cls.grader = users.create_superuser(email="staff@example.test", nickname="Correcteur")
        cls.calendar = AdventCalendar.objects.create(
            year=2026, title="Édition pilote", is_published=True,
            starts_at=cls.now - timedelta(days=1), ends_at=cls.now + timedelta(days=2),
        )
        cls.participant = PlayerSeason.objects.create(user=cls.player, calendar=cls.calendar)
        cls.other_participant = PlayerSeason.objects.create(user=cls.second, calendar=cls.calendar)
        cls.text_day = cls.make_day(1, AdventDay.QuestionType.TEXT)
        cls.single_day = cls.make_day(2, AdventDay.QuestionType.SINGLE)
        cls.multi_day = cls.make_day(3, AdventDay.QuestionType.MULTIPLE)
        cls.single_choices = cls.make_choices(cls.single_day)
        cls.multi_choices = cls.make_choices(cls.multi_day)

    @classmethod
    def make_day(cls, number, question_type):
        return AdventDay.objects.create(
            calendar=cls.calendar, day_number=number, title=f"Énigme {number}",
            starts_at=cls.now, ends_at=cls.now + timedelta(days=1),
            question_type=question_type, is_published=True, points=10,
            expected_answer="Solution privée",
            answer_explanation="Explication privée",
            grading_notes="Notes de correction privées",
        )

    @classmethod
    def make_choices(cls, day):
        return [
            AnswerChoice.objects.create(
                day=day, text=text, position=i, is_correct=i != 2,
            )
            for i, text in enumerate(("Alpha", "Bêta", "Gamma"), start=1)
            if day.question_type == AdventDay.QuestionType.MULTIPLE or i < 3
        ]

    def answer_url(self, day=None):
        return reverse("games:day_answer", args=[self.calendar.year, (day or self.text_day).day_number])

    def detail_url(self, day=None):
        return reverse("games:day_detail", args=[self.calendar.year, (day or self.text_day).day_number])

    def ranking_url(self):
        return reverse("games:leaderboard", args=[self.calendar.year])

    def preview_answer(self, answer, day=None, *, client=None, **fields):
        client = self.client if client is None else client
        return client.post(self.answer_url(day), {"action": "preview", "answer": answer, **fields})

    def confirm_answer(self, token, day=None, *, client=None, **fields):
        client = self.client if client is None else client
        return client.post(self.answer_url(day), {
            "action": "confirm", "confirmation_token": token, **fields,
        })

    def save_text_answer(self, answer="Réponse de test", *, user=None):
        submission, created = submit_answer(
            user=user or self.player, day=self.text_day, data={"answer": answer},
        )
        self.assertTrue(created)
        return submission

    def test_superuser_can_delete_trophy_and_its_awards(self):
        trophy = Trophy.objects.create(calendar=self.calendar, name="Test suppression", points=5, is_published=True)
        award = grant_trophy(trophy=trophy, participation=self.participant, grader=self.grader)
        self.client.force_login(self.grader)
        url = reverse("admin:scoring_trophy_delete", args=[trophy.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.post(url, {"post": "yes"})
        self.assertFalse(Trophy.objects.filter(pk=trophy.pk).exists())
        self.assertFalse(TrophyAward.objects.filter(pk=award.pk).exists())
        self.assertEqual(with_scores(PlayerSeason.objects.all()).get(pk=self.participant.pk).score, 0)

    def test_trophy_points_and_revocation(self):
        trophy = Trophy.objects.create(calendar=self.calendar, name="Test", points=5, is_published=True, single_winner=True)
        award = grant_trophy(trophy=trophy, participation=self.participant, grader=self.grader)
        self.assertEqual(with_scores(PlayerSeason.objects.all()).get(pk=self.participant.pk).score, 5)
        with self.assertRaises(ValidationError):
            grant_trophy(trophy=trophy, participation=self.other_participant, grader=self.grader)
        trophy.points = 9
        trophy.save(update_fields=["points"])
        self.assertEqual(with_scores(PlayerSeason.objects.all()).get(pk=self.participant.pk).balance, 5)
        revoke_trophy(award=award, grader=self.grader, reason="Erreur")
        self.assertEqual(with_scores(PlayerSeason.objects.all()).get(pk=self.participant.pk).score, 0)
        self.assertTrue(TrophyAward.objects.filter(pk=award.pk, revoked_at__isnull=False).exists())

    def test_text_requires_signed_confirmation_and_is_immutable_on_replay(self):
        self.client.force_login(self.player)
        self.assertContains(self.client.get(self.detail_url()), "<textarea")
        self.assertEqual(self.confirm_answer("").status_code, 400)
        first = self.preview_answer("Une réponse")
        second = self.preview_answer("Une autre réponse")
        self.assertContains(first, "Confirmer ta réponse")
        self.assertContains(first, "Une réponse")
        self.assertFalse(Submission.objects.exists())
        for preview in (first, first, second):
            self.assertRedirects(
                self.confirm_answer(preview.context["confirmation_token"], answer="altération"),
                self.detail_url(),
            )
        saved = Submission.objects.get()
        self.assertEqual(saved.answer_text, "Une réponse")
        self.assertEqual(saved.attempt_number, 1)
        self.assertEqual(saved.selected_choices, [])
        self.assertFalse(AnswerCorrection.objects.exists())
        self.assertContains(self.client.get(self.detail_url()), "en attente de correction")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Submission.objects.create(participation=self.participant, day=self.text_day, attempt_number=1)

    def test_qcu_and_qcm_are_saved_without_automatic_grading(self):
        self.client.force_login(self.player)
        for day, widget, submitted, choices in (
            (self.single_day, "radio", self.single_choices[0].pk, self.single_choices[:1]),
            (self.multi_day, "checkbox", [self.multi_choices[0].pk, self.multi_choices[2].pk],
             [self.multi_choices[0], self.multi_choices[2]]),
        ):
            with self.subTest(day=day):
                page = self.client.get(self.detail_url(day))
                self.assertContains(page, f'type="{widget}"')
                self.assertNotContains(page, "is_correct")
                self.assertNotContains(page, "Solution privée")
                self.assertNotContains(page, "Notes de correction privées")
                preview = self.preview_answer(submitted, day)
                self.assertRedirects(self.confirm_answer(preview.context["confirmation_token"], day), self.detail_url(day))
                saved = Submission.objects.get(day=day)
                self.assertEqual(saved.answer_text, "")
                self.assertEqual(saved.selected_choices, [{"id": c.pk, "text": c.text} for c in choices])
                self.assertFalse(saved.corrections.exists())

    def test_invalid_types_or_foreign_choices_are_refused(self):
        self.client.force_login(self.player)
        for day, data in (
            (self.text_day, "   "), (self.text_day, "X" * 4001),
            (self.single_day, self.multi_choices[0].pk),
            (self.single_day, [c.pk for c in self.single_choices]),
            (self.multi_day, [self.multi_choices[0].pk, self.single_choices[0].pk]),
            (self.multi_day, []),
        ):
            with self.subTest(day=day, data_type=type(data)):
                response = self.preview_answer(data, day)
                self.assertTrue(response.context["answer_form"].errors)
                self.assertIsNone(response.context["confirmation"])
        self.assertFalse(Submission.objects.exists())

    def test_choices_are_revalidated_at_confirmation_and_history_keeps_labels(self):
        self.client.force_login(self.player)
        choice = self.single_choices[0]
        preview = self.preview_answer(choice.pk, self.single_day)
        choice.delete()
        self.assertRedirects(
            self.confirm_answer(preview.context["confirmation_token"], self.single_day),
            self.detail_url(self.single_day),
        )
        self.assertFalse(Submission.objects.exists())
        choice = self.multi_choices[0]
        preview = self.preview_answer([choice.pk], self.multi_day)
        self.confirm_answer(preview.context["confirmation_token"], self.multi_day)
        choice.text = "Libellé modifié"
        choice.save(update_fields=["text"])
        self.assertEqual(Submission.objects.get().selected_choices[0]["text"], "Alpha")

    def test_post_csrf_authentication_and_active_membership(self):
        self.assertEqual(self.client.post(self.answer_url(), {"answer": "test"}).status_code, 302)
        self.client.force_login(self.outsider)
        self.assertEqual(self.preview_answer("test").status_code, 404)
        self.participant.is_active = False
        self.participant.save(update_fields=["is_active"])
        self.client.force_login(self.player)
        self.assertEqual(self.preview_answer("test").status_code, 404)
        with self.assertRaises(PermissionDenied):
            submit_answer(user=self.player, day=self.text_day, data={"answer": "test"})
        self.participant.is_active = True
        self.participant.save(update_fields=["is_active"])
        secure = Client(enforce_csrf_checks=True)
        secure.force_login(self.player)
        self.assertEqual(secure.get(self.answer_url()).status_code, 405)
        self.assertEqual(self.preview_answer("test", client=secure).status_code, 403)
        secure.get(self.detail_url())
        csrf = secure.cookies["csrftoken"].value
        preview = self.preview_answer("test", client=secure, csrfmiddlewaretoken=csrf)
        token = preview.context["confirmation_token"]
        self.assertEqual(self.confirm_answer(token, client=secure).status_code, 403)
        self.assertEqual(self.confirm_answer(token, client=secure, csrfmiddlewaretoken=csrf).status_code, 302)

    def test_confirmation_is_bound_to_the_player_and_to_the_day(self):
        self.client.force_login(self.player)
        token = self.preview_answer("test").context["confirmation_token"]
        self.assertEqual(self.confirm_answer(token, self.single_day).status_code, 400)
        self.client.force_login(self.second)
        self.assertEqual(self.confirm_answer(token).status_code, 400)
        self.assertFalse(Submission.objects.exists())

    def test_opening_closing_and_publication_are_enforced(self):
        self.client.force_login(self.player)
        with patch("games.models.timezone.now", return_value=self.text_day.starts_at - timedelta(microseconds=1)):
            self.assertEqual(self.preview_answer("test").status_code, 404)
        with patch("games.models.timezone.now", return_value=self.text_day.starts_at):
            token = self.preview_answer("test").context["confirmation_token"]
        with patch("games.models.timezone.now", return_value=self.text_day.ends_at):
            self.assertEqual(self.confirm_answer(token).status_code, 404)
        self.text_day.is_published = False
        self.text_day.save(update_fields=["is_published"])
        self.assertEqual(self.confirm_answer(token).status_code, 404)
        self.assertFalse(Submission.objects.exists())

    def test_zero_point_correction_is_visible_without_disclosing_the_solution(self):
        self.client.force_login(self.player)
        submission = self.save_text_answer()
        board_url = reverse("games:player_calendar", args=[self.calendar.year])
        self.assertContains(self.client.get(board_url), 'data-answer-state="pending"')
        grade_submission(submission=submission, points=0, comment="Retour du correcteur", grader=self.grader)
        detail = self.client.get(self.detail_url())
        self.assertContains(detail, "Points attribués <strong>0</strong>", html=True)
        self.assertContains(detail, "Retour du correcteur")
        self.assertNotContains(detail, "Solution privée")
        self.assertNotContains(detail, "Explication privée")
        self.assertNotContains(detail, "Notes de correction privées")
        self.assertContains(self.client.get(board_url), 'data-answer-state="graded"')
        with patch("games.models.timezone.now", return_value=self.text_day.ends_at):
            self.assertContains(self.client.get(self.detail_url()), "Solution privée")

    def test_corrections_replace_previous_points_and_bonus_increases_both_totals(self):
        submission = self.save_text_answer()
        with self.assertRaises(PermissionDenied):
            grade_submission(submission=submission, points=5, comment="", grader=self.player)
        with self.assertRaises(ValidationError):
            grade_submission(submission=submission, points=11, comment="", grader=self.grader)
        grade_submission(submission=submission, points=5, comment="", grader=self.grader)
        grade_submission(submission=submission, points=3, comment="Révision", grader=self.grader)
        grade_submission(submission=submission, points=3, comment="Révision", grader=self.grader)
        bonus = grant_bonus(
            bonus=ManualBonus(participation=self.participant, points=4, reason="Easter egg"),
            grader=self.grader,
        )
        self.assertEqual(bonus.granted_by, self.grader)
        self.assertIsNotNone(bonus.granted_at)
        self.assertEqual(list(submission.corrections.values_list("points", flat=True)), [3, 5])

        other, _ = submit_answer(
            user=self.player, day=self.single_day, data={"answer": self.single_choices[0].pk},
        )
        grade_submission(submission=other, points=2, comment="", grader=self.grader)
        grant_bonus(
            bonus=ManualBonus(participation=self.participant, points=1, reason="Autre bonus"),
            grader=self.grader,
        )
        total = with_scores(PlayerSeason.objects.all()).get(pk=self.participant.pk)
        self.assertEqual((total.answer_points, total.bonus_points, total.score, total.balance), (5, 5, 10, 10))
        with self.assertRaises(ValidationError):
            grant_bonus(
                bonus=ManualBonus(participation=self.participant, points=0, reason=""),
                grader=self.grader,
            )

    def test_leaderboard_has_shared_ranks_and_only_exposes_own_balance(self):
        self.assertEqual(self.client.get(self.ranking_url()).status_code, 302)
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(self.ranking_url()).status_code, 404)
        PlayerSeason.objects.create(user=self.outsider, calendar=self.calendar)
        for member in (self.participant, self.other_participant):
            grant_bonus(bonus=ManualBonus(participation=member, points=2, reason="Bonus"), grader=self.grader)
        submission = self.save_text_answer("Ma réponse demeure privée")
        grade_submission(submission=submission, points=0, comment="", grader=self.grader)
        self.client.force_login(self.second)
        response = self.client.get(self.ranking_url())
        self.assertEqual(response.context["ranking"], [
            {"rank": 1, "nickname": "Joueur", "score": 2},
            {"rank": 1, "nickname": "Deuxième", "score": 2},
            {"rank": 3, "nickname": "Visiteur", "score": 0},
        ])
        self.assertEqual(response.context["own_totals"], {"score": 2, "balance": 2})
        self.assertNotContains(response, self.player.email)
        self.assertNotContains(response, "Ma réponse demeure privée")
        self.other_participant.is_active = False
        self.other_participant.save(update_fields=["is_active"])
        self.assertEqual(self.client.get(self.ranking_url()).status_code, 404)

    def test_admin_can_grade_and_grant_bonus_and_warns_before_finalization(self):
        submission = self.save_text_answer()
        self.client.force_login(self.grader)
        season_admin = reverse("admin:games_adventcalendar_change", args=[self.calendar.pk])
        self.assertContains(self.client.get(season_admin), "1 réponse(s) en attente")
        response_admin = reverse("admin:scoring_submission_change", args=[submission.pk])
        form = self.client.get(response_admin)
        self.assertContains(form, "Notes de correction privées")
        self.assertContains(form, "Solution privée")
        self.assertContains(form, "Réponse de test")
        self.assertEqual(self.client.post(response_admin, {"points": 11}).status_code, 200)
        self.assertFalse(AnswerCorrection.objects.exists())
        self.assertEqual(self.client.post(response_admin, {"points": 0, "comment": "Correction zéro"}).status_code, 302)
        self.assertEqual(submission.corrections.get().corrected_by, self.grader)
        self.assertContains(self.client.get(response_admin), "Correction zéro")
        changelist = reverse("admin:scoring_submission_changelist")
        graded = self.client.get(changelist, {"correction": "graded"})
        self.assertEqual(list(graded.context["cl"].result_list), [submission])
        pending = self.client.get(changelist, {"correction": "pending"})
        self.assertEqual(list(pending.context["cl"].result_list), [])
        bonus_admin = reverse("admin:scoring_manualbonus_add")
        self.assertEqual(self.client.post(bonus_admin, {
            "participation": self.participant.pk, "points": 2, "reason": "Récompense",
        }).status_code, 302)
        bonus = ManualBonus.objects.get()
        self.assertEqual(bonus.granted_by, self.grader)
        self.assertEqual(bonus.reason, "Récompense")

    def test_end_of_game_allows_grading_but_finalization_locks_results_and_keeps_archive(self):
        submission = self.save_text_answer()
        with patch("games.models.timezone.now", return_value=self.calendar.ends_at):
            with self.assertRaises(ValidationError):
                submit_answer(user=self.second, day=self.text_day, data={"answer": "Trop tard"})
            grade_submission(submission=submission, points=6, comment="", grader=self.grader)
            self.calendar.is_finalized = True
            self.calendar.save(update_fields=["is_finalized"])
        with self.assertRaises(ValidationError):
            grade_submission(submission=submission, points=9, comment="", grader=self.grader)
        with self.assertRaises(ValidationError):
            grant_bonus(
                bonus=ManualBonus(participation=self.participant, points=1, reason="Trop tard"),
                grader=self.grader,
            )
        self.calendar.is_finalized = False
        with self.assertRaises(ValidationError):
            self.calendar.save(update_fields=["is_finalized"])
        self.client.force_login(self.grader)
        url = reverse("admin:scoring_submission_change", args=[submission.pk])
        self.assertContains(self.client.get(url), "6 point(s)")
        self.assertEqual(self.client.post(url, {"points": 9}).status_code, 403)
        bonus_admin = reverse("admin:scoring_manualbonus_add")
        result = self.client.post(bonus_admin, {
            "participation": self.participant.pk, "points": 1, "reason": "Trop tard",
        })
        self.assertContains(result, "Cette édition est clôturée définitivement.")
        self.assertFalse(ManualBonus.objects.exists())
        self.client.force_login(self.player)
        self.assertEqual(self.client.get(self.ranking_url()).context["own_totals"], {"score": 6, "balance": 6})
