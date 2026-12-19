"""Serializers for the to-do list API."""

from rest_framework import serializers

from .models import ToDoList


class ToDoListSerializer(serializers.ModelSerializer):
    """Serialize a to-do list without exposing its owner."""

    class Meta:
        model = ToDoList
        fields = ("id", "name", "position", "created_at")
        read_only_fields = ("id", "position", "created_at")


class ListOrderSerializer(serializers.Serializer):
    """Validate a complete ordering of the authenticated user's lists."""

    list_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=True,
    )

    def validate_list_ids(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError("Each list ID must appear only once.")
        return value
