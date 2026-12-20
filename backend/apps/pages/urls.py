"""URL configuration for server-rendered pages."""

from django.urls import path

from .preferences import preferences_page, settings_page
from .service_worker import service_worker
from .views import (
    DashboardView,
    HomeView,
    ListDetailView,
    ListsView,
    TaskCollectionView,
    login_page,
    logout_page,
    register_page,
    resend_verification_page,
)

urlpatterns = [
    path("service-worker.js", service_worker, name="service-worker"),
    path("", HomeView.as_view(), name="home"),
    path("login/", login_page, name="login"),
    path("register/", register_page, name="register"),
    path("resend-verification/", resend_verification_page, name="resend_verification"),
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("tasks/", TaskCollectionView.as_view(), name="all_tasks"),
    path(
        "completed/",
        TaskCollectionView.as_view(),
        {"completed": True},
        name="completed_tasks",
    ),
    path("lists/", ListsView.as_view(), name="lists"),
    path("lists/<int:pk>/", ListDetailView.as_view(), name="list_detail"),
    path("logout/", logout_page, name="logout"),
    path("preferences/", preferences_page, name="preferences"),
    path("settings/", settings_page, name="settings"),
]
