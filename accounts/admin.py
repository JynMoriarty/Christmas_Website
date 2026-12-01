
# Register your models here.

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.decorators import method_decorator
from django.utils.html import format_html
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_http_methods

from .models import User, RegistrationSettings
from .forms import (
    CustomUserCreationForm,
    CustomUserChangeForm,
    RegistrationSettingsForm,
)
from unfold.admin import ModelAdmin
from unfold.forms import AdminPasswordChangeForm

from django.contrib.auth.admin import GroupAdmin
from django.contrib.auth.models import Group



@admin.register(User)
class CustomUserAdmin(UserAdmin, ModelAdmin):

    change_password_form = AdminPasswordChangeForm
    warn_unsaved_form = True
    list_fullwidth = True
    list_filter_submit = True
    list_per_page = 30


    model = User
    add_form = CustomUserCreationForm
    form = CustomUserChangeForm

    list_display = (
        "email",
        "nickname",
        "is_staff",
        "is_active",
        "date_joined",
    )

    list_filter = (
        "is_staff",
        "is_superuser",
        "is_active",
    )

    search_fields = ("email", "nickname")

    ordering = ("email",)

    readonly_fields = ("last_login", "date_joined")

    fieldsets = (
        (
            "Identifiants",
            {
                "fields": (
                    "email",
                    "nickname",
                    "password",
                )
            },
        ),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        (
            "Dates",
            {
                "fields": (
                    "last_login",
                    "date_joined",
                )
            },
        ),
    )

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "nickname",
                    "password1",
                    "password2",
                    "is_staff",
                    "is_active",
                ),
            },
        ),
    )


@admin.register(RegistrationSettings)
class RegistrationSettingsAdmin(ModelAdmin):

    form = RegistrationSettingsForm

    list_display = (
        "registration_enabled",
        "code_configured",
        "updated_at",
    )

    fields = (
        "registration_enabled",
        "registration_code",
        "code_configured",
        "code_recovery_status",
        "reveal_link",
        "updated_at",
    )

    readonly_fields = (
        "code_configured",
        "code_recovery_status",
        "reveal_link",
        "updated_at",
    )

    @admin.display(
        boolean=True,
        description="Code configuré",
    )
    def code_configured(self, obj):
        return bool(obj.code_hash)

    @admin.display(description="Récupération du code")
    def code_recovery_status(self, obj):
        if obj.encrypted_code:
            return "Code conservé sous forme chiffrée."
        if obj.code_hash:
            return "Code existant vérifiable par hash. Remplacez-le pour pouvoir le récupérer."
        return "Aucun code configuré."

    def get_fields(self, request, obj=None):
        fields = super().get_fields(request, obj)
        if obj and obj.encrypted_code and request.user.has_perm("accounts.reveal_registration_code"):
            return fields
        return tuple(field for field in fields if field != "reveal_link")

    @admin.display(description="Consultation du code")
    def reveal_link(self, obj):
        if not obj.pk or not obj.encrypted_code:
            return ""
        return format_html(
            '<a href="{}">Révéler le code d’inscription</a>',
            reverse("admin:accounts_registrationsettings_reveal", args=[obj.pk]),
        )

    def get_urls(self):
        return [
            path(
                "<int:object_id>/reveal/",
                self.admin_site.admin_view(self.reveal_code),
                name="accounts_registrationsettings_reveal",
            ),
            *super().get_urls(),
        ]

    @method_decorator(require_http_methods(["GET", "POST"]))
    @sensitive_variables("code")
    def reveal_code(self, request, object_id):
        if not request.user.has_perm("accounts.reveal_registration_code"):
            raise PermissionDenied
        config = self.get_object(request, object_id)
        if config is None:
            raise Http404
        if not self.has_view_or_change_permission(request, config):
            raise PermissionDenied
        code, error_message = None, ""
        if request.method == "POST":
            try:
                code = config.recover_code()
            except ValidationError as error:
                error_message = error.messages[0]
            if code is None and not error_message:
                error_message = "Ce code existe uniquement sous forme de hash ou n’a pas été configuré."
        return TemplateResponse(request, "admin/accounts/registrationsettings/reveal.html", {
            **self.admin_site.each_context(request),
            "title": "Code d’inscription commun",
            "config": config,
            "code": code,
            "error_message": error_message,
        })

    @method_decorator(sensitive_post_parameters("registration_code"))
    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        return super().changeform_view(request, object_id, form_url, extra_context)

    def has_add_permission(self, request):
        return (
            super().has_add_permission(request)
            and not RegistrationSettings.objects.exists()
        )

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        obj.pk = 1
        if change and not form.cleaned_data.get("registration_code"):
            obj.save(update_fields=["registration_enabled", "updated_at"])
            return
        super().save_model(request, obj, form, change)


admin.site.site_header = "Christmas Website Administration"
admin.site.site_title = "Christmas Admin"
admin.site.index_title = "Tableau de bord"


admin.site.unregister(Group)


@admin.register(Group)
class CustomGroupAdmin(GroupAdmin, ModelAdmin):

    warn_unsaved_form = True
