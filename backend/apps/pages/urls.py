"""URL configuration for server-rendered pages."""

from django.urls import path

from .views import (
    DashboardView,
    HomeView,
    ListDetailView,
    ListsView,
    TaskCollectionView,
    login_page,
    logout_page,
    register_page,
)

urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("login/", login_page, name="login"),
    path("register/", register_page, name="register"),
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
]
