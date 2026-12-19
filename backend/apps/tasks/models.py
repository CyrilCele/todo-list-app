"""Task and reminder database models."""

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class Task(models.Model):
    """A task that belongs to a particular to-do list."""

    todo_list = models.ForeignKey(
        "todo_lists.ToDoList",
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    text = models.CharField(max_length=500)
    is_completed = models.BooleanField(default=False)
    priority = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("is_completed", "-priority", "-created_at", "id")

    def __str__(self):
        return self.text


class Reminder(models.Model):
    """A scheduled reminder with independent delivery tracking per channel."""

    class DeliveryStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    task = models.OneToOneField(
        Task,
        on_delete=models.CASCADE,
        related_name="reminder",
    )
    scheduled_at = models.DateTimeField()

    send_push = models.BooleanField(default=False)
    send_email = models.BooleanField(default=True)

    push_status = models.CharField(
        max_length=10,
        choices=DeliveryStatus.choices,
        default=DeliveryStatus.PENDING,
    )
    email_status = models.CharField(
        max_length=10,
        choices=DeliveryStatus.choices,
        default=DeliveryStatus.PENDING,
    )

    push_attempts = models.PositiveSmallIntegerField(default=0)
    email_attempts = models.PositiveSmallIntegerField(default=0)

    push_next_attempt_at = models.DateTimeField(null=True, blank=True)
    email_next_attempt_at = models.DateTimeField(null=True, blank=True)

    push_last_attempt_at = models.DateTimeField(null=True, blank=True)
    email_last_attempt_at = models.DateTimeField(null=True, blank=True)

    push_sent_at = models.DateTimeField(null=True, blank=True)
    email_sent_at = models.DateTimeField(null=True, blank=True)

    push_last_error = models.TextField(blank=True)
    email_last_error = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("scheduled_at", "id")
        indexes = (
            models.Index(
                fields=("scheduled_at", "push_status", "email_status"),
                name="reminder_due_status_idx",
            ),
        )
        constraints = (
            models.CheckConstraint(
                condition=Q(send_push=True) | Q(send_email=True),
                name="reminder_requires_delivery_channel",
            ),
        )

    def clean(self):
        super().clean()

        if not self.send_push and not self.send_email:
            raise ValidationError(
                "At least one reminder delivery channel must be selected."
            )

    def __str__(self):
        return f"Reminder for {self.task}"
