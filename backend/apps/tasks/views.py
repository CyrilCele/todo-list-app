"""Views for the task API."""

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.todo_lists.models import ToDoList

from .models import Reminder, Task
from .serializers import (
    ReminderSerializer,
    TaskSearchSerializer,
    TaskSerializer,
)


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

    @transaction.atomic
    def perform_update(self, serializer):
        task = serializer.save()

        if task.is_completed:
            Reminder.objects.filter(
                task=task,
                push_status=Reminder.DeliveryStatus.PENDING,
            ).update(
                push_status=Reminder.DeliveryStatus.CANCELLED,
                push_next_attempt_at=None,
            )
            Reminder.objects.filter(
                task=task,
                email_status=Reminder.DeliveryStatus.PENDING,
            ).update(
                email_status=Reminder.DeliveryStatus.CANCELLED,
                email_next_attempt_at=None,
            )


class ReminderDetailView(TaskParentListMixin, APIView):
    """Retrieve, create, replace, or delete a reminder for an owned task."""

    permission_classes = (IsAuthenticated,)

    def get_task(self):
        return get_object_or_404(
            Task.objects.select_related("todo_list").filter(
                todo_list=self.get_parent_list()
            ),
            pk=self.kwargs["task_id"],
        )

    def get(self, request, *args, **kwargs):
        task = self.get_task()
        reminder = get_object_or_404(Reminder, task=task)
        return Response(ReminderSerializer(reminder).data)

    @transaction.atomic
    def put(self, request, *args, **kwargs):
        task = self.get_task()

        if task.is_completed:
            return Response(
                {"error": "Completed tasks cannot have reminders."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        reminder = Reminder.objects.filter(task=task).first()
        serializer = ReminderSerializer(
            instance=reminder,
            data=request.data,
        )
        serializer.is_valid(raise_exception=True)
        saved_reminder = serializer.save(task=task)

        response_status = status.HTTP_200_OK if reminder else status.HTTP_201_CREATED
        return Response(
            ReminderSerializer(saved_reminder).data,
            status=response_status,
        )

    @transaction.atomic
    def delete(self, request, *args, **kwargs):
        task = self.get_task()
        reminder = get_object_or_404(Reminder, task=task)
        reminder.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class TaskSearchView(APIView):
    """Search tasks across all lists belonging to the authenticated user."""

    permission_classes = (IsAuthenticated,)

    def get(self, request, *args, **kwargs):
        query = request.query_params.get("q", "").strip()

        if len(query) > 120:
            return Response(
                {"error": "Search queries cannot exceed 120 characters."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not query:
            return Response([])

        tasks = (
            Task.objects.filter(
                todo_list__user=request.user,
                text__icontains=query,
            )
            .select_related("todo_list")
            .order_by("is_completed", "-priority", "-created_at", "id")[:20]
        )

        return Response(TaskSearchSerializer(tasks, many=True).data)
