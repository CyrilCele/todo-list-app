"""Task API URL configuration."""

from django.urls import path

from .views import ReminderDetailView, TaskDetailView, TaskListCreateView

urlpatterns = [
    path("", TaskListCreateView.as_view(), name="api-task-list"),
    path(
        "<int:task_id>/reminder/",
        ReminderDetailView.as_view(),
        name="api-task-reminder",
    ),
    path("<int:pk>/", TaskDetailView.as_view(), name="api-task-detail"),
]
