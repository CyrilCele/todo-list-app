"""Tests for Django administration configuration."""

import pytest
from apps.tasks.models import Task
from apps.todo_lists.models import ToDoList
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.urls import reverse

pytestmark = pytest.mark.django_db

User = get_user_model()


@pytest.fixture
def staff_user():
    return User.objects.create_superuser(
        email="admin@example.com",
        password="correct-horse-battery",
    )


@pytest.fixture
def regular_user():
    return User.objects.create_user(
        email="user@example.com",
        password="correct-horse-battery",
    )


class TestAdminRegistration:
    def test_all_application_models_are_registered(self):
        assert User in admin.site._registry
        assert ToDoList in admin.site._registry
        assert Task in admin.site._registry

    @pytest.mark.parametrize(
        "model",
        [User, ToDoList, Task],
    )
    def test_registered_models_have_expected_admin_classes(self, model):
        assert model in admin.site._registry


class TestAdminAccess:
    @pytest.mark.parametrize(
        ("app_label", "model_name"),
        [
            ("accounts", "user"),
            ("todo_lists", "todolist"),
            ("tasks", "task"),
        ],
    )
    def test_staff_user_can_view_model_changelist(
        self, client, staff_user, app_label, model_name
    ):
        client.force_login(staff_user)

        response = client.get(reverse(f"admin:{app_label}_{model_name}_changelist"))

        assert response.status_code == 200

    def test_non_staff_user_cannot_access_admin(self, client, regular_user):
        client.force_login(regular_user)

        response = client.get(reverse("admin:index"))

        assert response.status_code == 302
        assert response.url.startswith(reverse("admin:login"))
