from cryptography.fernet import Fernet
from django.conf import settings
from django.core.exceptions import ValidationError
from django.views.decorators.debug import sensitive_variables


@sensitive_variables("key")
def registration_code_cipher():
    key = settings.REGISTRATION_CODE_ENCRYPTION_KEY
    try:
        return Fernet(key)
    except (TypeError, ValueError) as error:
        raise ValidationError(
            "Configurez une clé Fernet valide dans DJANGO_REGISTRATION_CODE_KEY.",
        ) from error
