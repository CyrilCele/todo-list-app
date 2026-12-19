"""To-do list API URL configuration."""

from django.urls import path

from .views import ToDoListDetailView, ToDoListListCreateView

urlpatterns = [
    path("", ToDoListListCreateView.as_view(), name="api-list-list"),
    path("<int:pk>/", ToDoListDetailView.as_view(), name="api-list-detail"),
]
