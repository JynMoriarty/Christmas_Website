from django.urls import path

from . import views
from .artwork_studio import artwork_studio, figure_gallery, house_preview


app_name = "games"


urlpatterns = [
    path("studio/", artwork_studio, name="artwork_studio"),
    path("studio/house/", house_preview, name="artwork_studio_house"),
    path("studio/figures/", figure_gallery, name="artwork_studio_figures"),

    path(
        "preview/",
        views.calendar_preview,
        name="calendar_preview",
    ),
    path("<int:year>/", views.player_calendar, name="player_calendar"),
    path("<int:year>/join/", views.join_edition, name="join_edition"),
    path("<int:year>/ranking/", views.leaderboard, name="leaderboard"),
    path("<int:year>/trophies/", views.trophy_gallery, name="trophy_gallery"),
    path("<int:year>/day/<int:day_number>/", views.day_detail, name="day_detail"),
    path("<int:year>/day/<int:day_number>/bonus/", views.day_bonus, name="day_bonus"),
    path("<int:year>/day/<int:day_number>/answer/", views.day_answer, name="day_answer"),
    path("<int:year>/day/<int:day_number>/image/", views.day_image, name="day_image"),

]
