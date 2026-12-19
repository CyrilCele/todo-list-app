"""Serializers for the task API."""

from rest_framework import serializers

from .models import Task


class TaskSerializer(serializers.ModelSerializer):
    """Serialize a task without exposing or allowing changes to its parent list."""

    class Meta:
        model = Task
        fields = ("id", "text", "is_completed", "created_at")
        read_only_fields = ("id", "created_at")
