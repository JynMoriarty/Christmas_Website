from django.core.exceptions import ImproperlyConfigured
from django.core.mail.backends.base import BaseEmailBackend


class DisabledEmailBackend(BaseEmailBackend):
    """Refuse explicitement l'envoi lorsque le site est lancé sans SMTP."""

    def send_messages(self, email_messages):
        if email_messages and not self.fail_silently:
            raise ImproperlyConfigured("L’envoi de courriels est désactivé sur ce service.")
        return 0
