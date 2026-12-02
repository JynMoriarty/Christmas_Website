from django.contrib.auth import SESSION_KEY, get_user_model
from django.test import Client, TestCase
from django.urls import reverse


class PasswordManagementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            email="player@example.test", nickname="Flocon", password="Old!7secret",
        )

    def data(self, **overrides):
        return {"old_password": "Old!7secret", "new_password1": "New!9phrase",
                "new_password2": "New!9phrase", **overrides}

    def test_public_help_and_login_link(self):
        self.assertContains(self.client.get(reverse("login")), reverse("password_forgot"))
        self.assertContains(self.client.get(reverse("password_forgot")), "organisateur")
        self.assertEqual(self.client.post(reverse("password_forgot")).status_code, 405)

    def test_change_requires_login(self):
        url = reverse("password_change")
        self.assertRedirects(self.client.get(url), reverse("login") + "?next=" + url)
        self.assertEqual(self.client.post(url, self.data()).status_code, 302)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Old!7secret"))

    def test_invalid_changes_preserve_password(self):
        self.client.force_login(self.user)
        for data in (self.data(old_password="wrong"), self.data(new_password2="Different!8"),
                     self.data(new_password1="abcdefgh9", new_password2="abcdefgh9")):
            with self.subTest(data=data):
                response = self.client.post(reverse("password_change"), data)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["form"].errors)
                self.user.refresh_from_db()
                self.assertTrue(self.user.check_password("Old!7secret"))

    def test_success_keeps_current_session_and_invalidates_other_session(self):
        self.client.force_login(self.user)
        other = Client()
        other.force_login(self.user)
        self.assertContains(self.client.get(reverse("home")), reverse("password_change"))
        self.assertRedirects(self.client.post(reverse("password_change"), self.data()), reverse("home"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("New!9phrase"))
        self.assertFalse(self.user.check_password("Old!7secret"))
        self.assertEqual(self.client.session[SESSION_KEY], str(self.user.pk))
        other.get(reverse("home"))
        self.assertNotIn(SESSION_KEY, other.session)

    def test_csrf_required(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        url = reverse("password_change")
        self.assertEqual(client.post(url, self.data()).status_code, 403)
        client.get(url)
        self.assertRedirects(client.post(url, self.data(csrfmiddlewaretoken=client.cookies["csrftoken"].value)), reverse("home"))
