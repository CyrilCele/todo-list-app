"""Authenticated account preference pages."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required(login_url="login")
def preferences_page(request):
    return render(
        request,
        "app/preferences.html",
        {
            "page_title": "Preferences",
        },
    )


@login_required(login_url="login")
def settings_page(request):
    return render(
        request,
        "app/settings.html",
        {
            "page_title": "Settings",
        },
    )
