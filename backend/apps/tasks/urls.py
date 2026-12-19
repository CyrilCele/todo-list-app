"""Task API URL configuration."""

from django.urls import path

from .views import TaskDetailView, TaskListCreateView

urlpatterns = [
    path("", TaskListCreateView.as_view(), name="api-task-list"),
    path("<int:pk>/", TaskDetailView.as_view(), name="api-task-detail"),
]
