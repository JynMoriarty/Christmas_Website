
from django.urls import path

from .views import (
    home_view,
    archives_view,
    register_view,
    CustomLoginView,
    CustomLogoutView,
)


urlpatterns = [
    path("", home_view, name="home"),
    path("archives/", archives_view, name="archives"),

    path(
        "register/",
        register_view,
        name="register",
    ),

    path(
        "login/",
        CustomLoginView.as_view(),
        name="login",
    ),

    path(
        "logout/",
        CustomLogoutView.as_view(),
        name="logout",
    ),
]
