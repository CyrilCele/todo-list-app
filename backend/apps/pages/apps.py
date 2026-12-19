"""Configuration for the server-rendered pages app."""

from django.apps import AppConfig


class PagesConfig(AppConfig):
    """Application configuration for HTML pages."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.pages"
    label = "pages"
