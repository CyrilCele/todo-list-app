"""Root URL configuration for the To-Do List App."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("", include("apps.pages.urls")),
    path("admin/", admin.site.urls),
    path("api-auth/", include("rest_framework.urls")),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/lists/", include("apps.todo_lists.urls")),
]
