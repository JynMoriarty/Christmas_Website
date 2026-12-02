
from django.urls import path
from django.views.decorators.cache import never_cache
from django.views.generic import TemplateView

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
    path("cgu/", never_cache(TemplateView.as_view(template_name="accounts/terms.html")), name="terms"),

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
