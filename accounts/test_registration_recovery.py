from datetime import timedelta

from cryptography.fernet import Fernet
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Permission
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from games.models import AdventCalendar, PlayerSeason

from .models import RegistrationSettings


class InvitationRecoveryTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.key = Fernet.generate_key().decode()
        self.enterContext(override_settings(REGISTRATION_CODE_ENCRYPTION_KEY=self.key))
        self.settings_row = RegistrationSettings.objects.create(
            pk=1, code_hash=make_password("legacy-code"), registration_enabled=True,
        )
        users = get_user_model().objects
        self.staff = users.create_user(email="staff@example.test", nickname="Équipe", is_staff=True)
        self.admin = users.create_superuser(email="admin@example.test", nickname="Admin")
        self.change_url = reverse("admin:accounts_registrationsettings_change", args=[1])
        self.reveal_url = reverse("admin:accounts_registrationsettings_reveal", args=[1])

    def permission(self, codename):
        return Permission.objects.get(content_type__app_label="accounts", codename=codename)

    def test_legacy_code_still_registers_with_a_usable_password(self):
        page = self.client.get(reverse("register"))
        self.assertNotContains(page, "usable_password")
        self.assertNotContains(page, "legacy-code")
        self.assertNotContains(self.client.get(reverse("login")), "legacy-code")
        self.assertTrue(self.settings_row.verify_code("legacy-code"))
        self.assertIsNone(self.settings_row.recover_code())
        result = self.client.post(reverse("register"), {
            "nickname": "Nouveau",
            "email": "new@example.test",
            "password1": "Long-fir-tree-1234!",
            "password2": "Long-fir-tree-1234!",
            "invitation_code": "legacy-code",
            "usable_password": "false",
        })
        self.assertRedirects(result, reverse("home"))
        player = get_user_model().objects.get(email="new@example.test")
        self.assertTrue(player.check_password("Long-fir-tree-1234!"))

    def test_replacement_is_encrypted_and_blank_edit_preserves_both_values(self):
        code = "Une clé <test> à quatre mots"
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(self.change_url), "vérifiable par hash")
        response = self.client.post(self.change_url, {
            "registration_enabled": "on", "registration_code": code,
        })
        self.assertEqual(response.status_code, 302)
        self.settings_row.refresh_from_db()
        self.assertTrue(self.settings_row.verify_code(code))
        self.assertFalse(self.settings_row.verify_code("legacy-code"))
        self.assertEqual(self.settings_row.recover_code(), code)
        stored = self.settings_row.code_hash, self.settings_row.encrypted_code
        self.assertNotIn(code, "".join(stored))
        self.assertFalse(LogEntry.objects.filter(change_message__contains=code).exists())
        self.assertContains(self.client.get(self.change_url), self.reveal_url)
        self.assertNotContains(self.client.get(self.change_url), "&lt;test&gt;")
        self.assertEqual(
            self.client.post(self.change_url, {"registration_code": ""}).status_code, 302,
        )
        self.settings_row.refresh_from_db()
        self.assertFalse(self.settings_row.registration_enabled)
        self.assertEqual((self.settings_row.code_hash, self.settings_row.encrypted_code), stored)

    def test_reveal_requires_both_permissions_csrf_and_explicit_post(self):
        code = "recoverable-invitation"
        self.settings_row.set_code(code)
        self.settings_row.save()
        self.assertEqual(self.client.get(self.reveal_url).status_code, 302)
        self.staff.user_permissions.add(self.permission("view_registrationsettings"))
        self.client.force_login(self.staff)
        self.assertNotContains(self.client.get(self.change_url), self.reveal_url)
        self.assertEqual(self.client.post(self.reveal_url).status_code, 403)
        self.staff.user_permissions.remove(self.permission("view_registrationsettings"))
        self.staff.user_permissions.add(self.permission("reveal_registration_code"))
        self.assertEqual(self.client.post(self.reveal_url).status_code, 403)
        self.staff.user_permissions.add(self.permission("view_registrationsettings"))

        secure = Client(enforce_csrf_checks=True)
        secure.force_login(self.staff)
        page = secure.get(self.reveal_url)
        self.assertNotContains(page, code)
        self.assertEqual(secure.post(self.reveal_url).status_code, 403)
        result = secure.post(self.reveal_url, {"csrfmiddlewaretoken": secure.cookies["csrftoken"].value})
        self.assertContains(result, code)
        self.assertContains(result, "Copier le code")
        self.assertIn("no-store", result["Cache-Control"])
        self.assertNotIn(code, self.reveal_url)

    def test_missing_or_changed_key_does_not_break_hash_validation(self):
        self.settings_row.set_code("original")
        self.settings_row.save()
        self.client.force_login(self.admin)
        with self.settings(REGISTRATION_CODE_ENCRYPTION_KEY=""):
            response = self.client.post(self.change_url, {
                "registration_enabled": "on", "registration_code": "new-secret",
            })
            self.assertContains(response, "DJANGO_REGISTRATION_CODE_KEY")
            self.assertNotContains(response, "new-secret")
        with self.settings(REGISTRATION_CODE_ENCRYPTION_KEY=Fernet.generate_key().decode()):
            self.assertContains(self.client.post(self.reveal_url), "ne peut pas être déchiffré")
        self.settings_row.refresh_from_db()
        self.assertTrue(self.settings_row.verify_code("original"))


class PlayerLandingTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.password = "Long-fir-tree-5678!"
        self.player = get_user_model().objects.create_user(
            email="player@example.test", nickname="Joueur", password=self.password,
        )
        now = timezone.now()
        self.edition = AdventCalendar.objects.create(
            title="Avent", year=2026, is_published=True, registration_enabled=True,
            starts_at=now - timedelta(hours=1), ends_at=now + timedelta(hours=1),
        )
        self.calendar_url = reverse("games:player_calendar", args=[2026])

    def test_login_redirects_directly_to_the_current_calendar(self):
        PlayerSeason.objects.create(user=self.player, calendar=self.edition)
        result = self.client.post(reverse("login"), {
            "username": self.player.email, "password": self.password,
        })
        self.assertRedirects(result, self.calendar_url)
        self.assertRedirects(self.client.get(reverse("home")), self.calendar_url)

    def test_login_without_membership_offers_only_the_join_action(self):
        result = self.client.post(reverse("login"), {
            "username": self.player.email, "password": self.password,
        }, follow=True)
        self.assertContains(result, "Rejoindre l’édition")
        self.assertNotContains(result, "En cours")
        self.assertFalse(PlayerSeason.objects.exists())
        join = reverse("games:join_edition", args=[2026])
        self.assertEqual(self.client.get(join).status_code, 405)
        self.assertRedirects(self.client.post(join), self.calendar_url)

    def test_no_accessible_edition_keeps_archives_link(self):
        self.edition.registration_enabled = False
        self.edition.save(update_fields=["registration_enabled"])
        self.client.force_login(self.player)
        page = self.client.get(reverse("home"))
        self.assertContains(page, "Aucune édition accessible")
        self.assertNotContains(page, "Rejoindre l’édition")
        self.assertContains(page, reverse("archives"))
