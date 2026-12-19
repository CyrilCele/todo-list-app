"""Django administration configuration for to-do lists."""

from django.contrib import admin

from .models import ToDoList


@admin.register(ToDoList)
class ToDoListAdmin(admin.ModelAdmin):
    """Admin configuration for to-do lists."""

    list_display = ("name", "user", "created_at")
    list_filter = ("created_at",)
    search_fields = ("name", "user__email")
    readonly_fields = ("created_at",)
    ordering = ("-created_at",)
