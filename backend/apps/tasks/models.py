# Create your models here.

from django.db import models


class Task(models.Model):
    """A task that belongs to a particular to-do list."""

    todo_list = models.ForeignKey(
        "todo_lists.ToDoList",
        on_delete=models.CASCADE,
        related_name="tasks",
    )

    text = models.CharField(max_length=500)

    is_completed = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["is_completed", "created_at", "id"]

    def __str__(self):
        return self.text
