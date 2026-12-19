"""Tests for the task API."""

import pytest
from apps.tasks.models import Task
from apps.todo_lists.models import ToDoList
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db

User = get_user_model()

TASKS_URL = "/api/v1/lists/{list_id}/tasks/"
PASSWORD = "correct-horse-battery"


@pytest.fixture
def user():
    return User.objects.create_user(
        email="owner@example.com",
        password=PASSWORD,
    )


@pytest.fixture
def other_user():
    return User.objects.create_user(
        email="other@example.com",
        password=PASSWORD,
    )


@pytest.fixture
def api_client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def todo_list(user):
    return ToDoList.objects.create(user=user, name="Groceries")


@pytest.fixture
def other_list(other_user):
    return ToDoList.objects.create(user=other_user, name="Private list")


@pytest.fixture
def second_list(user):
    return ToDoList.objects.create(user=user, name="Work")


@pytest.fixture
def task(todo_list):
    return Task.objects.create(todo_list=todo_list, text="Buy milk")


class TestTaskCollection:
    def test_list_returns_only_tasks_in_requested_list(
        self, api_client, todo_list, second_list, task
    ):
        second_task = Task.objects.create(
            todo_list=second_list,
            text="Finish report",
        )

        response = api_client.get(TASKS_URL.format(list_id=todo_list.id))

        assert response.status_code == 200
        assert len(response.data) == 1
        assert response.data[0]["id"] == task.id
        assert response.data[0]["text"] == "Buy milk"
        assert set(response.data[0]) == {
            "id",
            "text",
            "is_completed",
            "created_at",
        }
        assert second_task.id not in [item["id"] for item in response.data]

    def test_list_returns_empty_array_when_list_has_no_tasks(
        self, api_client, todo_list
    ):
        response = api_client.get(TASKS_URL.format(list_id=todo_list.id))

        assert response.status_code == 200
        assert response.data == []

    def test_create_task_assigns_requested_parent_list(self, api_client, todo_list):
        response = api_client.post(
            TASKS_URL.format(list_id=todo_list.id),
            {"text": "Buy bread"},
            format="json",
        )

        assert response.status_code == 201
        created_task = Task.objects.get()
        assert created_task.todo_list == todo_list
        assert created_task.text == "Buy bread"
        assert created_task.is_completed is False
        assert response.data["id"] == created_task.id

    def test_create_ignores_submitted_parent_list(
        self, api_client, todo_list, second_list
    ):
        response = api_client.post(
            TASKS_URL.format(list_id=todo_list.id),
            {"text": "Buy bread", "todo_list": second_list.id},
            format="json",
        )

        assert response.status_code == 201
        created_task = Task.objects.get()
        assert created_task.todo_list == todo_list

    @pytest.mark.parametrize(
        "payload",
        [
            {},
            {"text": ""},
            {"text": "   "},
            {"text": "x" * 501},
        ],
    )
    def test_create_rejects_invalid_text(self, api_client, todo_list, payload):
        response = api_client.post(
            TASKS_URL.format(list_id=todo_list.id),
            payload,
            format="json",
        )

        assert response.status_code == 400
        assert set(response.data) == {"error"}
        assert Task.objects.count() == 0

    def test_create_accepts_text_at_maximum_length(self, api_client, todo_list):
        task_text = "x" * 500

        response = api_client.post(
            TASKS_URL.format(list_id=todo_list.id),
            {"text": task_text},
            format="json",
        )

        assert response.status_code == 201
        assert Task.objects.get().text == task_text


class TestTaskDetail:
    def test_retrieve_task(self, api_client, todo_list, task):
        response = api_client.get(f"{TASKS_URL.format(list_id=todo_list.id)}{task.id}/")

        assert response.status_code == 200
        assert response.data["id"] == task.id
        assert response.data["text"] == "Buy milk"

    def test_replace_task(self, api_client, todo_list, task):
        response = api_client.put(
            f"{TASKS_URL.format(list_id=todo_list.id)}{task.id}/",
            {"text": "Buy eggs", "is_completed": True},
            format="json",
        )

        assert response.status_code == 200
        task.refresh_from_db()
        assert task.text == "Buy eggs"
        assert task.is_completed is True

    def test_partially_update_task(self, api_client, todo_list, task):
        response = api_client.patch(
            f"{TASKS_URL.format(list_id=todo_list.id)}{task.id}/",
            {"text": "Buy eggs"},
            format="json",
        )

        assert response.status_code == 200
        task.refresh_from_db()
        assert task.text == "Buy eggs"

    def test_complete_task(self, api_client, todo_list, task):
        response = api_client.patch(
            f"{TASKS_URL.format(list_id=todo_list.id)}{task.id}/",
            {"is_completed": True},
            format="json",
        )

        assert response.status_code == 200
        task.refresh_from_db()
        assert task.is_completed is True

    def test_reopen_completed_task(self, api_client, todo_list, task):
        task.is_completed = True
        task.save()

        response = api_client.patch(
            f"{TASKS_URL.format(list_id=todo_list.id)}{task.id}/",
            {"is_completed": False},
            format="json",
        )

        assert response.status_code == 200
        task.refresh_from_db()
        assert task.is_completed is False

    def test_update_rejects_invalid_text(self, api_client, todo_list, task):
        response = api_client.patch(
            f"{TASKS_URL.format(list_id=todo_list.id)}{task.id}/",
            {"text": "   "},
            format="json",
        )

        assert response.status_code == 400
        task.refresh_from_db()
        assert task.text == "Buy milk"

    def test_update_cannot_change_parent_list(
        self, api_client, todo_list, second_list, task
    ):
        response = api_client.patch(
            f"{TASKS_URL.format(list_id=todo_list.id)}{task.id}/",
            {"text": "Updated", "todo_list": second_list.id},
            format="json",
        )

        assert response.status_code == 200
        task.refresh_from_db()
        assert task.todo_list == todo_list

    def test_delete_task(self, api_client, todo_list, task):
        response = api_client.delete(
            f"{TASKS_URL.format(list_id=todo_list.id)}{task.id}/"
        )

        assert response.status_code == 204
        assert not Task.objects.filter(id=task.id).exists()

    def test_nonexistent_task_returns_404(self, api_client, todo_list):
        response = api_client.get(f"{TASKS_URL.format(list_id=todo_list.id)}99999/")

        assert response.status_code == 404


class TestTaskOwnership:
    @pytest.mark.parametrize(
        "method",
        ["get", "post"],
    )
    def test_other_users_list_collection_is_not_accessible(
        self, api_client, other_list, method
    ):
        url = TASKS_URL.format(list_id=other_list.id)
        response = (
            api_client.post(url, {"text": "Attempt"}, format="json")
            if method == "post"
            else api_client.get(url)
        )

        assert response.status_code == 404
        assert Task.objects.count() == 0

    @pytest.mark.parametrize(
        "method",
        ["get", "put", "patch", "delete"],
    )
    def test_other_users_list_task_is_not_accessible(
        self, api_client, other_list, method
    ):
        foreign_task = Task.objects.create(
            todo_list=other_list,
            text="Private task",
        )
        url = f"{TASKS_URL.format(list_id=other_list.id)}{foreign_task.id}/"
        payload = {"text": "Hijacked"} if method in {"put", "patch"} else None

        response = (
            getattr(api_client, method)(url, payload, format="json")
            if payload is not None
            else getattr(api_client, method)(url)
        )

        assert response.status_code == 404
        foreign_task.refresh_from_db()
        assert foreign_task.text == "Private task"

    def test_task_from_another_owned_list_returns_404(
        self, api_client, todo_list, second_list
    ):
        other_task = Task.objects.create(
            todo_list=second_list,
            text="Work task",
        )

        response = api_client.get(
            f"{TASKS_URL.format(list_id=todo_list.id)}{other_task.id}/"
        )

        assert response.status_code == 404
        assert Task.objects.filter(id=other_task.id).exists()

    def test_nonexistent_parent_list_returns_404(self, api_client):
        response = api_client.get(TASKS_URL.format(list_id=99999))

        assert response.status_code == 404


class TestTaskAuthentication:
    @pytest.mark.parametrize(
        ("method", "url", "payload"),
        [
            ("get", "/api/v1/lists/1/tasks/", None),
            ("post", "/api/v1/lists/1/tasks/", {"text": "Buy milk"}),
            ("get", "/api/v1/lists/1/tasks/1/", None),
            ("put", "/api/v1/lists/1/tasks/1/", {"text": "Updated"}),
            ("patch", "/api/v1/lists/1/tasks/1/", {"is_completed": True}),
            ("delete", "/api/v1/lists/1/tasks/1/", None),
        ],
    )
    def test_unauthenticated_requests_are_rejected(self, method, url, payload):
        client = APIClient()

        if payload is None:
            response = getattr(client, method)(url)
        else:
            response = getattr(client, method)(url, payload, format="json")

        assert response.status_code == 401
        assert set(response.data) == {"error"}


class TestTaskValidationAndOrdering:
    def test_put_rejects_invalid_text(self, api_client, todo_list, task):
        response = api_client.put(
            f"{TASKS_URL.format(list_id=todo_list.id)}{task.id}/",
            {"text": "   ", "is_completed": False},
            format="json",
        )

        assert response.status_code == 400
        task.refresh_from_db()
        assert task.text == "Buy milk"

    def test_list_orders_incomplete_tasks_before_completed_tasks(
        self, api_client, todo_list
    ):
        completed_task = Task.objects.create(
            todo_list=todo_list,
            text="Completed task",
            is_completed=True,
        )
        incomplete_task = Task.objects.create(
            todo_list=todo_list,
            text="Incomplete task",
            is_completed=False,
        )

        response = api_client.get(TASKS_URL.format(list_id=todo_list.id))

        assert response.status_code == 200
        assert [item["id"] for item in response.data] == [
            incomplete_task.id,
            completed_task.id,
        ]
