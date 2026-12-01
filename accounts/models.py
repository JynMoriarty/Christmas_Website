
from cryptography.fernet import InvalidToken
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.contrib.auth.hashers import make_password, check_password
from django.core.exceptions import ValidationError
from django.db import models
from django.views.decorators.debug import sensitive_variables

from .code_encryption import registration_code_cipher


class UserManager(BaseUserManager):

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("L'adresse email est obligatoire.")

        email = self.normalize_email(email).strip().lower()

        user = self.model(
            email=email,
            **extra_fields,
        )

        user.set_password(password)
        user.save(using=self._db)

        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("is_staff doit être True.")

        if extra_fields.get("is_superuser") is not True:
            raise ValueError("is_superuser doit être True.")

        return self.create_user(
            email,
            password,
            **extra_fields,
        )


class User(AbstractUser):

    username = None

    email = models.EmailField(unique=True)

    nickname = models.CharField(
        max_length=30,
        unique=True,
        verbose_name="Pseudo",
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["nickname"]

    objects = UserManager()

    def __str__(self):
        return self.nickname


class RegistrationSettings(models.Model):

    code_hash = models.CharField(
        max_length=255,
        blank=True,
        editable=False,
    )

    encrypted_code = models.TextField(blank=True, editable=False)

    registration_enabled = models.BooleanField(
        default=False,
        verbose_name="Inscriptions ouvertes",
    )

    updated_at = models.DateTimeField(auto_now=True)

    @sensitive_variables("raw_code")
    def set_code(self, raw_code):
        self.encrypted_code = registration_code_cipher().encrypt(raw_code.encode("utf-8")).decode("ascii")
        self.code_hash = make_password(raw_code)

    @sensitive_variables("code")
    def recover_code(self):
        if not self.encrypted_code:
            return None
        try:
            code = registration_code_cipher().decrypt(self.encrypted_code).decode("utf-8")
        except (InvalidToken, UnicodeDecodeError) as error:
            raise ValidationError("Le code ne peut pas être déchiffré avec la clé actuelle.") from error
        if not check_password(code, self.code_hash):
            raise ValidationError("Le code chiffré ne correspond pas au code d’inscription actif.")
        return code

    def verify_code(self, raw_code):
        return (
            self.registration_enabled
            and bool(self.code_hash)
            and check_password(raw_code, self.code_hash)
        )

    class Meta:
        verbose_name = "Configuration des inscriptions"
        verbose_name_plural = "Configuration des inscriptions"
        permissions = (("reveal_registration_code", "Peut révéler le code d'inscription commun"),)
        constraints = [
            models.CheckConstraint(
                condition=models.Q(id=1),
                name="single_registration_settings",
            )
        ]

    def __str__(self):
        return "Configuration des inscriptions"
