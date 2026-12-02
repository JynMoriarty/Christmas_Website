from datetime import datetime

from django import forms
from django.conf import settings
from django.contrib import messages
from django.core import signing
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseBadRequest
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from unfold.widgets import UnfoldAdminSelectWidget

from .figure_visibility import effective_figure_state, may_change_visibility, may_view_visibility
from .models import AdventCalendar, StoryFigureVisibility


URL_NAME = "admin:games_adventcalendar_figure_visibility"
CONFIRMATION_SALT = "games.figure-visibility"
MODE = StoryFigureVisibility.Mode
QUICK_MODES = {"show": MODE.VISIBLE, "hide": MODE.HIDDEN}


class EditionSelectionForm(forms.Form):
    calendar = forms.ModelChoiceField(
        label="Édition", queryset=AdventCalendar.objects.select_related("figure_visibility").defer("board_design"),
        widget=UnfoldAdminSelectWidget,
    )


class FigureVisibilityForm(forms.ModelForm):
    class Meta:
        model = StoryFigureVisibility
        fields = ("mode", "reveal_at")
        widgets = {
            "mode": UnfoldAdminSelectWidget,
            "reveal_at": forms.DateTimeInput(format="%Y-%m-%dT%H:%M:%S", attrs={"type": "datetime-local", "step": 1}),
        }


@require_http_methods(["GET", "POST"])
def visibility_page(request, admin_site):
    if not may_view_visibility(request):
        raise PermissionDenied
    can_change = may_change_visibility(request)
    if request.method == "POST" and not can_change:
        raise PermissionDenied

    selection = EditionSelectionForm(request.GET if "calendar" in request.GET else None)
    if selection.is_bound:
        calendar = selection.cleaned_data["calendar"] if selection.is_valid() else None
    else:
        calendar = selection.fields["calendar"].queryset.first()
        selection.initial["calendar"] = calendar

    context = {**admin_site.each_context(request), "title": "Lutins cachés", "selection": selection,
               "calendar": calendar, "can_change": can_change, "vancouver_zone": settings.TIME_ZONE}
    if calendar is None:
        if request.method == "POST":
            return HttpResponseBadRequest("Sélectionne une édition valide.")
        return render(request, "admin/games/figure_visibility/change.html", context)

    config = getattr(calendar, "figure_visibility", None) or StoryFigureVisibility(calendar=calendar)
    edition_url = f"{reverse(URL_NAME)}?calendar={calendar.pk}"
    context.update(config=config, edition_url=edition_url, effective_state=effective_figure_state(calendar).value)

    # Django interprète et affiche la date du formulaire dans ce fuseau, même si
    # une autre zone horaire est active pour la requête.
    with timezone.override(settings.TIME_ZONE):
        form = FigureVisibilityForm(instance=config)
        if request.method == "POST":
            action = request.POST.get("action")
            if action == "confirm":
                return _save_confirmation(request, calendar, edition_url)
            if action in QUICK_MODES:
                return _confirm(request, context, QUICK_MODES[action], config.reveal_at)
            if action != "save":
                return HttpResponseBadRequest("Action inconnue.")
            form = FigureVisibilityForm(request.POST, instance=config)
            if form.is_valid():
                return _confirm(request, context, form.cleaned_data["mode"], form.cleaned_data["reveal_at"])
        return render(request, "admin/games/figure_visibility/change.html", {**context, "form": form})


def _confirm(request, context, mode, reveal_at):
    token = signing.dumps({
        "calendar": context["calendar"].pk,
        "user": request.user.pk,
        "mode": mode,
        "reveal_at": reveal_at.isoformat() if reveal_at else None,
    }, salt=CONFIRMATION_SALT)
    return render(request, "admin/games/figure_visibility/confirm.html", {
        **context, "title": "Confirmer la visibilité des lutins", "mode_label": MODE(mode).label,
        "reveal_at": reveal_at, "token": token,
    })


def _save_confirmation(request, calendar, edition_url):
    try:
        data = signing.loads(request.POST.get("confirmation", ""), salt=CONFIRMATION_SALT, max_age=600)
    except signing.BadSignature:
        return HttpResponseBadRequest("Confirmation invalide ou expirée.")
    if data["calendar"] != calendar.pk or data["user"] != request.user.pk:
        return HttpResponseBadRequest("Cette confirmation ne correspond pas à l’édition sélectionnée.")

    StoryFigureVisibility.objects.update_or_create(calendar=calendar, defaults={
        "mode": data["mode"],
        "reveal_at": datetime.fromisoformat(data["reveal_at"]) if data["reveal_at"] else None,
    })
    messages.success(request, "La visibilité des lutins a été enregistrée.")
    return redirect(edition_url)
