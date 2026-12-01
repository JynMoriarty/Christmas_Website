
from django import forms
from unfold.forms import (
    UserCreationForm,
    UserChangeForm,
)
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm as PublicUserCreationForm


from .code_encryption import registration_code_cipher
from .models import User, RegistrationSettings


class CustomUserCreationForm(UserCreationForm):

    class Meta:
        model = User
        fields = ("email", "nickname")


class CustomUserChangeForm(UserChangeForm):

    class Meta:
        model = User
        fields = "__all__"


class RegistrationCodeInput(forms.PasswordInput):
    input_type = "text"


class RegistrationSettingsForm(forms.ModelForm):

    registration_code = forms.CharField(
        label="Nouveau code d'inscription",
        max_length=128,
        required=False,
        widget=RegistrationCodeInput(attrs={"autocomplete": "off", "spellcheck": "false"}),
        help_text="Laisser vide pour conserver le code actuel.",
    )

    class Meta:
        model = RegistrationSettings
        fields = ("registration_enabled",)

    def clean(self):
        cleaned_data = super().clean()

        enabled = cleaned_data.get("registration_enabled")
        code = cleaned_data.get("registration_code")

        if code:
            try:
                registration_code_cipher()
            except forms.ValidationError as error:
                self.add_error("registration_code", error)

        if enabled and not code and not self.instance.code_hash:
            self.add_error(
                "registration_code",
                "Définis un code avant d'ouvrir les inscriptions.",
            )

        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)

        code = self.cleaned_data.get("registration_code")

        if code:
            instance.set_code(code)

        if commit:
            instance.save()

        return instance




class RegisterForm(PublicUserCreationForm):

    invitation_code = forms.CharField(
        label="Code d'inscription",
        max_length=128,
        widget=forms.TextInput(
            attrs={
                "placeholder": "Ton code d'inscription",
                "autocomplete": "off",
            }
        ),
    )

    class Meta:
        model = User
        fields = (
            "nickname",
            "email",
            "password1",
            "password2",
            "invitation_code",
        )

        labels = {
            "nickname": "Pseudo",
            "email": "Adresse email",
        }

        widgets = {
            "nickname": forms.TextInput(
                attrs={
                    "placeholder": "Ton pseudo",
                    "autocomplete": "nickname",
                }
            ),
            "email": forms.EmailInput(
                attrs={
                    "placeholder": "Ton adresse email",
                    "autocomplete": "email",
                }
            ),
        }

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "Cette adresse email est déjà utilisée."
            )

        return email

    def clean_invitation_code(self):
        code = self.cleaned_data["invitation_code"]

        registration = RegistrationSettings.objects.filter(
            pk=1
        ).first()

        if not registration or not registration.verify_code(code):
            raise forms.ValidationError(
                "Code invalide ou inscriptions fermées."
            )

        return code


class LoginForm(AuthenticationForm):

    username = forms.EmailField(
        label="Adresse email",
        widget=forms.EmailInput(
            attrs={
                "placeholder": "Ton adresse email",
                "autocomplete": "email",
                "autofocus": True,
            }
        ),
    )

    password = forms.CharField(
        label="Mot de passe",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "placeholder": "Ton mot de passe",
                "autocomplete": "current-password",
            }
        ),
    )

    def clean_username(self):
        return self.cleaned_data["username"].strip().lower()
