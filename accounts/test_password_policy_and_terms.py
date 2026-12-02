from django.contrib.auth import SESSION_KEY, get_user_model
from django.contrib.auth.hashers import identify_hasher, make_password
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse
from unfold.forms import AdminPasswordChangeForm

from .forms import CustomUserCreationForm, RegisterForm
from .models import RegistrationSettings


class PasswordPolicyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        RegistrationSettings.objects.create(
            pk=1, registration_enabled=True, code_hash=make_password("code-de-test"),
        )
        cls.user = get_user_model().objects.create_user(
            email="joueur@example.test", nickname="Joueur", password="anciennephrase",
        )

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def registration_data(self, password):
        return {
            "nickname": "Lutin",
            "email": "lutin@example.test",
            "password1": password,
            "password2": password,
            "invitation_code": "code-de-test",
        }

    def test_registration_form_rejects_each_missing_requirement(self):
        cases = {
            "f9!qx2p": "password_too_short",
            "29!38+72": "password_missing_letter",
            "fz!qzxpb": "password_missing_digit",
            "f9zqx2pb": "password_missing_special",
            "f9zqx2p ": "password_missing_special",
            "f9zqx2p\u00a0": "password_missing_special",
            "f9zqx2p\t": "password_missing_special",
        }
        for password, error in cases.items():
            with self.subTest(error=error, password=password):
                form = RegisterForm(self.registration_data(password))
                self.assertTrue(form.has_error("password2", error))

    def test_registration_accepts_eight_characters_without_uppercase_and_keeps_csrf(self):
        client = Client(enforce_csrf_checks=True)
        register_url = reverse("register")
        page = client.get(register_url)
        self.assertContains(
            page, "8 caractères minimum, avec au moins une lettre, un chiffre et un caractère spécial.",
        )
        data = self.registration_data("f9!qx2pb")
        self.assertEqual(client.post(register_url, data).status_code, 403)
        response = client.post(register_url, {
            **data, "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
        })
        self.assertRedirects(response, reverse("home"))
        user = get_user_model().objects.get(email=data["email"])
        self.assertTrue(user.check_password(data["password1"]))
        self.assertEqual(identify_hasher(user.password).algorithm, "pbkdf2_sha256")

    def test_django_keeps_common_password_and_personal_similarity_checks(self):
        with self.assertRaises(ValidationError) as common:
            validate_password("password")
        self.assertIn("password_too_common", {error.code for error in common.exception.error_list})
        user = get_user_model()(email="abcdef8@example.test")
        with self.assertRaises(ValidationError) as similar:
            validate_password("abcdef8!", user)
        self.assertIn("password_too_similar", {error.code for error in similar.exception.error_list})

    def test_admin_creation_and_password_change_apply_shared_rules(self):
        for password, valid in (("f9zqx2pb", False), ("f9!qx2pb", True)):
            with self.subTest(valid=valid):
                data = self.registration_data(password) | {"usable_password": "true"}
                add_form = CustomUserCreationForm(data)
                change_form = AdminPasswordChangeForm(self.user, data)
                for form in (add_form, change_form):
                    self.assertEqual(form.is_valid(), valid, form.errors)
                    if not valid:
                        self.assertTrue(form.has_error("password2", "password_missing_special"))
                if valid:
                    change_form.save()
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("f9!qx2pb"))

    def test_existing_password_can_still_be_used_to_log_in(self):
        response = self.client.post(reverse("login"), {
            "username": self.user.email,
            "password": "anciennephrase",
        })
        self.assertRedirects(response, reverse("home"))
        self.assertEqual(self.client.session[SESSION_KEY], str(self.user.pk))


class TermsPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.registration = RegistrationSettings.objects.create(
            pk=1, registration_enabled=True, code_hash=make_password("code-de-test"),
        )
        cls.user = get_user_model().objects.create_user(
            email="joueur@example.test", nickname="Joueur",
        )

    def test_terms_are_public_and_keep_the_exact_article_five_paragraph(self):
        self.assertEqual(reverse("terms"), "/cgu/")
        page = self.client.get(reverse("terms"))
        self.assertContains(page, 'href="/"')
        self.assertContains(page, "Règlement officiel du Haut Conseil des Lutins")
        self.assertContains(page, "<h2>Article 5 — Dispositions administratives exceptionnelles</h2>", html=True)
        self.assertContains(page, (
            "<p>Les participants particulièrement consciencieux qui prennent le temps "
            "de lire ces conditions jusqu'ici peuvent bénéficier d'une disposition exceptionnelle : "
            "si vous lisez ceci et que vous m'envoyez par message : "
            "« T'es trop beau Jeff le BG », vous recevrez des points bonus.</p>"
        ), html=True)
        self.assertContains(page, "Article 10 — Esprit de Noël")

    def test_terms_remain_available_when_registration_is_closed(self):
        self.registration.registration_enabled = False
        self.registration.save(update_fields=["registration_enabled"])
        self.assertContains(self.client.get(reverse("register")), "Les inscriptions sont actuellement fermées.")
        self.assertContains(self.client.get(reverse("terms")), "Conditions générales d'utilisation")

    def test_terms_link_is_present_in_all_three_footers(self):
        for route in ("login", "register", "home"):
            with self.subTest(route=route):
                if route == "home":
                    self.client.force_login(self.user)
                attributes = 'class="auth-terms-link" ' if route != "home" else ""
                self.assertContains(
                    self.client.get(reverse(route)),
                    f"<a {attributes}href=\"/cgu/\">Conditions générales d'utilisation</a>",
                    html=True,
                )
