from unittest.mock import patch

from django.core.cache import cache
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse

from .middleware import LIMITS, WINDOW_SECONDS, client_ip


@override_settings(RENDER_PROXY=False)
class AuthenticationRateLimitTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        clock = patch("accounts.middleware.time", return_value=2 * WINDOW_SECONDS + 12)
        self.clock = clock.start()
        self.addCleanup(clock.stop)

    def test_all_three_endpoints_have_independent_limits(self):
        for route, (field, account_limit, _, _) in LIMITS.items():
            with self.subTest(route=route):
                path = reverse(route)
                for _ in range(account_limit):
                    response = self.client.post(path, {field: "someone@example.test"})
                    self.assertEqual(response.status_code, 200)
                response = self.client.post(path, {field: " SOMEONE@EXAMPLE.TEST "})
                self.assertEqual(response.status_code, 429)
                self.assertEqual(response["Retry-After"], str(WINDOW_SECONDS - 12))
                self.assertEqual(response["Cache-Control"], "no-store")
                self.assertEqual(self.client.get(path).status_code, 200)
                self.assertEqual(self.client.post(path, {field: "someone-else@example.test"}).status_code, 200)

    def test_limit_expires_without_locking_account(self):
        path = reverse("login")
        for _ in range(LIMITS["login"][1]):
            self.client.post(path, {"username": "player@example.test"})
        self.assertEqual(self.client.post(path, {"username": "player@example.test"}).status_code, 429)
        self.clock.return_value = 3 * WINDOW_SECONDS
        self.assertEqual(self.client.post(path, {"username": "player@example.test"}).status_code, 200)

    @patch.dict(LIMITS, {"login": ("username", 8, 2, 100)})
    def test_client_forwarding_headers_do_not_bypass_peer_limit(self):
        path = reverse("login")
        for index, expected in enumerate((200, 200, 429)):
            response = self.client.post(
                path,
                {"username": f"test{index}@example.test"},
                REMOTE_ADDR="192.0.2.1",
                HTTP_X_FORWARDED_FOR=f"203.0.113.{index}",
                HTTP_CF_CONNECTING_IP=f"203.0.113.{index}",
            )
            self.assertEqual(response.status_code, expected)

    @override_settings(RENDER_PROXY=True)
    @patch.dict(LIMITS, {"login": ("username", 8, 2, 3)})
    def test_render_edge_quota_and_service_budget(self):
        path = reverse("login")
        for index, (edge_ip, expected) in enumerate((
            ("198.51.100.1", 200), ("198.51.100.1", 200), ("198.51.100.1", 429),
            ("198.51.100.2", 200), ("198.51.100.3", 429),
        )):
            response = self.client.post(
                path,
                {"username": f"test{index}@example.test"},
                REMOTE_ADDR="192.0.2.1",
                HTTP_CF_CONNECTING_IP=edge_ip,
                HTTP_X_FORWARDED_FOR=f"203.0.113.{index}",
            )
            self.assertEqual(response.status_code, expected)

    @override_settings(RENDER_PROXY=True)
    def test_invalid_or_missing_render_header_uses_network_peer(self):
        factory = RequestFactory()
        for untrusted in ("", "not-an-ip", "198.51.100.1, 198.51.100.2"):
            request = factory.get(
                "/", REMOTE_ADDR="192.0.2.8", HTTP_CF_CONNECTING_IP=untrusted,
                HTTP_X_FORWARDED_FOR="198.51.100.1",
            )
            self.assertEqual(client_ip(request), "192.0.2.8")
        request = factory.get("/", HTTP_CF_CONNECTING_IP="2001:0db8::1")
        self.assertEqual(client_ip(request), "2001:db8::1")

    def test_requests_rejected_by_csrf_do_not_consume_authentication_quota(self):
        client = Client(enforce_csrf_checks=True)
        path = reverse("login")
        for _ in range(LIMITS["login"][1] + 1):
            self.assertEqual(client.post(path, {"username": "player@example.test"}).status_code, 403)
        client.get(path)
        token = client.cookies["csrftoken"].value
        self.assertEqual(client.post(path, {
            "username": "player@example.test",
            "csrfmiddlewaretoken": token,
        }).status_code, 200)
