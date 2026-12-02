
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView, PasswordChangeView
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import render, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_safe

from games.models import AdventCalendar

from .forms import RegisterForm, LoginForm
from .models import RegistrationSettings


def current_edition():
    now = timezone.now()
    published = AdventCalendar.objects.filter(
        is_published=True, is_finalized=False, ends_at__gt=now,
    ).defer("board_design")
    return (
        AdventCalendar.objects.running_at(now).defer("board_design").first()
        or published.filter(starts_at__gt=now).order_by("starts_at", "year").first()
    )


def player_calendar_url(user, calendar):
    if calendar and user.seasons.filter(calendar=calendar, is_active=True).exists():
        return reverse("games:player_calendar", args=[calendar.year])
    return None


@never_cache
@require_safe
def home_view(request):
    if not request.user.is_authenticated:
        return redirect("register")
    calendar = current_edition()
    destination = player_calendar_url(request.user, calendar)
    if destination:
        return redirect(destination)

    can_join = (
        calendar and calendar.can_join
        and not request.user.seasons.filter(calendar=calendar).exists()
    )
    return render(request, "home.html", {"edition_to_join": calendar if can_join else None})


@never_cache
@login_required
@require_safe
def archives_view(request):
    editions = AdventCalendar.objects.filter(
        Q(is_finalized=True) | Q(ends_at__lte=timezone.now()),
        is_published=True, players__user=request.user, players__is_active=True,
    ).defer("board_design")
    return render(request, "accounts/archives.html", {"editions": editions})


@never_cache
@sensitive_post_parameters("invitation_code", "password1", "password2")
@require_http_methods(["GET", "POST"])
def register_view(request):

    if request.user.is_authenticated:
        return redirect("home")

    form = RegisterForm(request.POST or None)

    registration = RegistrationSettings.objects.filter(
        pk=1
    ).first()

    registration_open = bool(
        registration
        and registration.registration_enabled
        and registration.code_hash
    )

    if request.method == "POST" and form.is_valid():

        try:
            with transaction.atomic():

                registration = (
                    RegistrationSettings.objects
                    .select_for_update()
                    .filter(pk=1)
                    .first()
                )

                if not registration or not registration.verify_code(
                    form.cleaned_data["invitation_code"]
                ):
                    form.add_error(
                        "invitation_code",
                        "Code invalide ou inscriptions fermées.",
                    )
                else:
                    user = form.save()

            if not form.errors:
                login(request, user)

                messages.success(
                    request,
                    "Ton compte a bien été créé !",
                )

                return redirect(player_calendar_url(user, current_edition()) or "home")

        except IntegrityError:
            form.add_error(
                None,
                "Cette adresse email ou ce pseudo est déjà utilisé.",
            )

    return render(
        request,
        "accounts/register.html",
        {
            "form": form,
            "registration_open": registration_open,
        },
    )


class CustomLoginView(LoginView):

    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def get_default_redirect_url(self):
        return (
            player_calendar_url(self.request.user, current_edition())
            or super().get_default_redirect_url()
        )


class CustomLogoutView(LogoutView):

    next_page = "login"


class PlayerPasswordChangeView(PasswordChangeView):
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("home")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Ton mot de passe a bien été modifié !")
        return response
