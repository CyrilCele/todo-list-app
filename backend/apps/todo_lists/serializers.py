"""Serializers for the to-do list API."""

from rest_framework import serializers

from .models import ToDoList


class ToDoListSerializer(serializers.ModelSerializer):
    """Serialize a to-do list without exposing its owner."""

    class Meta:
        model = ToDoList
        fields = ("id", "name", "created_at")
        read_only_fields = ("id", "created_at")
