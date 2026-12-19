"""Serializers for the task API."""

from rest_framework import serializers

from .models import Task


class TaskSerializer(serializers.ModelSerializer):
    """Serialize a task without exposing or allowing changes to its parent list."""

    class Meta:
        model = Task
        fields = ("id", "text", "is_completed", "priority", "created_at")
        read_only_fields = ("id", "created_at")


class ReminderSerializer(serializers.ModelSerializer):
    """Validate reminder schedules and expose delivery tracking."""

    class Meta:
        from .models import Reminder

        model = Reminder
        fields = (
            "id",
            "scheduled_at",
            "send_push",
            "send_email",
            "push_status",
            "email_status",
            "push_attempts",
            "email_attempts",
            "push_sent_at",
            "email_sent_at",
            "push_last_error",
            "email_last_error",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "push_status",
            "email_status",
            "push_attempts",
            "email_attempts",
            "push_sent_at",
            "email_sent_at",
            "push_last_error",
            "email_last_error",
            "created_at",
            "updated_at",
        )

    def validate_scheduled_at(self, value):
        from django.utils import timezone

        if value <= timezone.now():
            raise serializers.ValidationError("Reminder time must be in the future.")
        return value

    def validate(self, attrs):
        send_push = attrs.get(
            "send_push",
            getattr(self.instance, "send_push", False),
        )
        send_email = attrs.get(
            "send_email",
            getattr(self.instance, "send_email", True),
        )

        if not send_push and not send_email:
            raise serializers.ValidationError(
                "At least one delivery channel must be selected."
            )

        return attrs

    @staticmethod
    def _delivery_defaults(validated_data, instance=None):
        from .models import Reminder

        send_push = validated_data.get(
            "send_push",
            getattr(instance, "send_push", False),
        )
        send_email = validated_data.get(
            "send_email",
            getattr(instance, "send_email", True),
        )

        push_status = (
            Reminder.DeliveryStatus.PENDING
            if send_push
            else Reminder.DeliveryStatus.CANCELLED
        )
        email_status = (
            Reminder.DeliveryStatus.PENDING
            if send_email
            else Reminder.DeliveryStatus.CANCELLED
        )

        return {
            "push_status": push_status,
            "email_status": email_status,
            "push_attempts": 0,
            "email_attempts": 0,
            "push_next_attempt_at": None,
            "email_next_attempt_at": None,
            "push_last_attempt_at": None,
            "email_last_attempt_at": None,
            "push_sent_at": None,
            "email_sent_at": None,
            "push_last_error": "",
            "email_last_error": "",
        }

    def create(self, validated_data):
        from .models import Reminder

        return Reminder.objects.create(
            **validated_data,
            **self._delivery_defaults(validated_data),
        )

    def update(self, instance, validated_data):
        for field, value in validated_data.items():
            setattr(instance, field, value)

        for field, value in self._delivery_defaults(validated_data, instance).items():
            setattr(instance, field, value)

        instance.save()
        return instance


class TaskSearchSerializer(serializers.ModelSerializer):
    """Expose task search results with their parent list information."""

    list_id = serializers.IntegerField(source="todo_list_id", read_only=True)
    list_name = serializers.CharField(source="todo_list.name", read_only=True)

    class Meta:
        model = Task
        fields = (
            "id",
            "text",
            "is_completed",
            "priority",
            "created_at",
            "list_id",
            "list_name",
        )
