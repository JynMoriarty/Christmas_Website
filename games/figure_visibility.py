from enum import Enum

from django.utils import timezone

from .models import AdventCalendar, StoryFigureVisibility


class FigureState(Enum):
    VISIBLE = "Visibles sur le site"
    HIDDEN = "Masqués par la configuration"
    WAITING = "Masqués jusqu’à la date de révélation"
    DRAFT = "Masqués · édition non publiée"
    UPCOMING = "Masqués · édition à venir"
    ENDED = "Masqués · édition terminée"
    FINALIZED = "Masqués · édition clôturée"


def effective_figure_state(calendar, *, now=None):
    now = timezone.now() if now is None else now
    if calendar.is_finalized:
        return FigureState.FINALIZED
    if not calendar.is_published or calendar.starts_at is None or calendar.ends_at is None:
        return FigureState.DRAFT
    if now >= calendar.ends_at:
        return FigureState.ENDED
    if now < calendar.starts_at:
        return FigureState.UPCOMING

    config = getattr(calendar, "figure_visibility", None)
    if config is None or config.mode == StoryFigureVisibility.Mode.HIDDEN:
        return FigureState.HIDDEN
    if config.mode == StoryFigureVisibility.Mode.VISIBLE:
        return FigureState.VISIBLE
    if config.mode == StoryFigureVisibility.Mode.SCHEDULED and config.reveal_at is not None:
        return FigureState.VISIBLE if now >= config.reveal_at else FigureState.WAITING
    return FigureState.HIDDEN


def figures_are_visible(calendar=None):
    now = timezone.now()
    if calendar is None:
        calendar = (
            AdventCalendar.objects.running_at(now).select_related("figure_visibility").defer("board_design").first()
        )
    return calendar is not None and effective_figure_state(calendar, now=now) == FigureState.VISIBLE


def may_change_visibility(request):
    return request.user.is_active and request.user.is_staff and request.user.has_perm("games.change_storyfigurevisibility")


def may_view_visibility(request):
    user = request.user
    return user.is_active and user.is_staff and (
        user.has_perm("games.view_storyfigurevisibility") or user.has_perm("games.change_storyfigurevisibility")
    )
