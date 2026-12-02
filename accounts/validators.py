from unicodedata import category

from django.core.exceptions import ValidationError


class PasswordCompositionValidator:
    def validate(self, password, user=None):
        errors = []
        if not any(character.isalpha() for character in password):
            errors.append(ValidationError(
                "Le mot de passe doit contenir au moins une lettre.",
                code="password_missing_letter",
            ))
        if not any(character.isdecimal() for character in password):
            errors.append(ValidationError(
                "Le mot de passe doit contenir au moins un chiffre.",
                code="password_missing_digit",
            ))
        if not any(category(character).startswith(("P", "S")) for character in password):
            errors.append(ValidationError(
                "Le mot de passe doit contenir au moins un caractère spécial hors espaces.",
                code="password_missing_special",
            ))
        if errors:
            raise ValidationError(errors)

    def get_help_text(self):
        return "Votre mot de passe doit contenir une lettre, un chiffre et un caractère spécial."
