"""To-do list API URL configuration."""

from django.urls import include, path

from .views import (
    ToDoListDetailView,
    ToDoListListCreateView,
    ToDoListOrderView,
)

urlpatterns = [
    path("", ToDoListListCreateView.as_view(), name="api-list-list"),
    path("order/", ToDoListOrderView.as_view(), name="api-list-order"),
    path("<int:pk>/", ToDoListDetailView.as_view(), name="api-list-detail"),
    path("<int:list_id>/tasks/", include("apps.tasks.urls")),
]
