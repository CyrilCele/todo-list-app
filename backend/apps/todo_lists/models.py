"""To-do list database model."""

from django.conf import settings
from django.db import models


class ToDoList(models.Model):
    """A to-do list belonging to one registered user."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="todo_lists",
    )
    name = models.CharField(max_length=100)
    position = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("position", "created_at", "id")

    def __str__(self):
        return self.name
