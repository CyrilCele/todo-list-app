"""Root URL configuration for the To-Do List App."""

from apps.tasks.views import TaskSearchView
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("accounts/", include("allauth.urls")),
    path("", include("apps.pages.urls")),
    path("admin/", admin.site.urls),
    path("api-auth/", include("rest_framework.urls")),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/tasks/search/", TaskSearchView.as_view(), name="api-task-search"),
    path("api/v1/lists/", include("apps.todo_lists.urls")),
]
