from pathlib import Path
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, override_settings

from .mail import DisabledEmailBackend
from .middleware import RenderProxyMiddleware
from .storage import require_persistent_storage


class ProductionSupportTests(SimpleTestCase):
    def test_storage_refuses_an_unmounted_directory_before_writing(self):
        with (
            patch.object(Path, "is_mount", return_value=False),
            patch("config.storage.TemporaryFile") as probe,
            self.assertRaisesMessage(ImproperlyConfigured, "Le disque persistant est indisponible"),
        ):
            require_persistent_storage(Path.cwd(), prepare_media=True)
        probe.assert_not_called()

    def test_storage_reports_a_write_error(self):
        with (
            patch.object(Path, "is_mount", return_value=True),
            patch("config.storage.TemporaryFile", side_effect=PermissionError("read only")),
            self.assertRaisesMessage(ImproperlyConfigured, "est inutilisable"),
        ):
            require_persistent_storage(Path.cwd())

    @override_settings(SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"))
    def test_proxy_only_accepts_the_exact_https_marker(self):
        factory = RequestFactory()
        middleware = RenderProxyMiddleware(lambda request: HttpResponse(str(request.is_secure())))
        self.assertEqual(middleware(factory.get("/", HTTP_X_FORWARDED_PROTO="https")).content, b"True")
        for value in ("http", "https,http", "https, https", ""):
            request = factory.get("/", HTTP_X_FORWARDED_PROTO=value)
            self.assertEqual(middleware(request).content, b"False")

    def test_disabled_email_backend_does_not_report_a_successful_send(self):
        with self.assertRaisesMessage(ImproperlyConfigured, "L’envoi de courriels est désactivé"):
            DisabledEmailBackend().send_messages([object()])
        self.assertEqual(DisabledEmailBackend(fail_silently=True).send_messages([object()]), 0)
