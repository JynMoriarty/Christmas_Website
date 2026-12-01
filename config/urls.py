
from django.contrib import admin
from django.urls import path, include


urlpatterns = [

    path(
        "admin/",
        admin.site.urls,
    ),

    path(
        "calendar/",
        include("games.urls"),
    ),

    path(
        "",
        include("accounts.urls"),
    ),

]
