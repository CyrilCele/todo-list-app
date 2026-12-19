"""Django administration configuration for tasks."""

from django.contrib import admin

from .models import Task


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    """Admin configuration for tasks."""

    list_display = ("text", "todo_list", "is_completed", "created_at")
    list_filter = ("is_completed", "created_at")
    search_fields = ("text", "todo_list__name", "todo_list__user__email")
    readonly_fields = ("created_at",)
    ordering = ("is_completed", "-created_at")
