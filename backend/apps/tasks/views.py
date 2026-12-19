"""Views for the task API."""

from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from apps.todo_lists.models import ToDoList

from .models import Task
from .serializers import TaskSerializer


class TaskParentListMixin:
    """Provide the authenticated user's parent list."""

    def get_parent_list(self):
        return get_object_or_404(
            ToDoList,
            pk=self.kwargs["list_id"],
            user=self.request.user,
        )


class TaskListCreateView(TaskParentListMixin, generics.ListCreateAPIView):
    """List tasks in an owned list or create a task in that list."""

    serializer_class = TaskSerializer
    permission_classes = (IsAuthenticated,)

    def get_queryset(self):
        return Task.objects.filter(todo_list=self.get_parent_list())

    def perform_create(self, serializer):
        serializer.save(todo_list=self.get_parent_list())


class TaskDetailView(TaskParentListMixin, generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or delete a task in an owned list."""

    serializer_class = TaskSerializer
    permission_classes = (IsAuthenticated,)

    def get_queryset(self):
        return Task.objects.filter(todo_list=self.get_parent_list())
