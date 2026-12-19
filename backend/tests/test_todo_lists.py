"""Tests for the to-do list API."""

import pytest
from apps.todo_lists.models import ToDoList
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db

User = get_user_model()

LISTS_URL = "/api/v1/lists/"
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


class TestListCollection:
    def test_list_returns_only_authenticated_users_lists(
        self, api_client, user, other_user
    ):
        owned_list = ToDoList.objects.create(user=user, name="My list")
        ToDoList.objects.create(user=other_user, name="Other list")

        response = api_client.get(LISTS_URL)

        assert response.status_code == 200
        assert len(response.data) == 1
        assert response.data[0]["id"] == owned_list.id
        assert response.data[0]["name"] == "My list"
        assert set(response.data[0]) == {"id", "name", "created_at"}

    def test_list_returns_empty_array_when_user_has_no_lists(self, api_client):
        response = api_client.get(LISTS_URL)

        assert response.status_code == 200
        assert response.data == []

    def test_create_list_assigns_authenticated_user(self, api_client, user):
        response = api_client.post(
            LISTS_URL,
            {"name": "Work"},
            format="json",
        )

        assert response.status_code == 201
        created_list = ToDoList.objects.get()
        assert created_list.user == user
        assert created_list.name == "Work"
        assert response.data["id"] == created_list.id
        assert set(response.data) == {"id", "name", "created_at"}

    def test_create_ignores_submitted_user_id(self, api_client, user, other_user):
        response = api_client.post(
            LISTS_URL,
            {"name": "Private", "user": other_user.id},
            format="json",
        )

        assert response.status_code == 201
        created_list = ToDoList.objects.get()
        assert created_list.user == user

    @pytest.mark.parametrize(
        "payload",
        [
            {},
            {"name": ""},
            {"name": "   "},
            {"name": "x" * 101},
        ],
    )
    def test_create_rejects_invalid_names(self, api_client, payload):
        response = api_client.post(LISTS_URL, payload, format="json")

        assert response.status_code == 400
        assert set(response.data) == {"error"}
        assert ToDoList.objects.count() == 0

    def test_create_accepts_name_at_maximum_length(self, api_client, user):
        name = "x" * 100

        response = api_client.post(
            LISTS_URL,
            {"name": name},
            format="json",
        )

        assert response.status_code == 201
        assert ToDoList.objects.get(user=user).name == name


class TestListDetail:
    def test_retrieve_owned_list(self, api_client, todo_list):
        response = api_client.get(f"{LISTS_URL}{todo_list.id}/")

        assert response.status_code == 200
        assert response.data["id"] == todo_list.id
        assert response.data["name"] == "Groceries"

    def test_replace_owned_list(self, api_client, todo_list):
        response = api_client.put(
            f"{LISTS_URL}{todo_list.id}/",
            {"name": "Household"},
            format="json",
        )

        assert response.status_code == 200
        todo_list.refresh_from_db()
        assert todo_list.name == "Household"

    def test_partially_update_owned_list(self, api_client, todo_list):
        response = api_client.patch(
            f"{LISTS_URL}{todo_list.id}/",
            {"name": "Shopping"},
            format="json",
        )

        assert response.status_code == 200
        todo_list.refresh_from_db()
        assert todo_list.name == "Shopping"

    def test_update_rejects_invalid_name(self, api_client, todo_list):
        response = api_client.patch(
            f"{LISTS_URL}{todo_list.id}/",
            {"name": "   "},
            format="json",
        )

        assert response.status_code == 400
        todo_list.refresh_from_db()
        assert todo_list.name == "Groceries"

    def test_update_cannot_change_owner(self, api_client, todo_list, other_user, user):
        response = api_client.patch(
            f"{LISTS_URL}{todo_list.id}/",
            {"name": "Updated", "user": other_user.id},
            format="json",
        )

        assert response.status_code == 200
        todo_list.refresh_from_db()
        assert todo_list.user == user

    def test_delete_owned_list(self, api_client, todo_list):
        response = api_client.delete(f"{LISTS_URL}{todo_list.id}/")

        assert response.status_code == 204
        assert not ToDoList.objects.filter(id=todo_list.id).exists()

    def test_nonexistent_list_returns_404(self, api_client):
        response = api_client.get(f"{LISTS_URL}99999/")

        assert response.status_code == 404


class TestListOwnership:
    @pytest.mark.parametrize(
        ("method", "payload"),
        [
            ("get", None),
            ("put", {"name": "Hijacked"}),
            ("patch", {"name": "Hijacked"}),
            ("delete", None),
        ],
    )
    def test_other_users_list_is_not_accessible(
        self, api_client, other_user, method, payload
    ):
        foreign_list = ToDoList.objects.create(
            user=other_user,
            name="Private list",
        )

        response = (
            getattr(api_client, method)(
                f"{LISTS_URL}{foreign_list.id}/",
                payload,
                format="json",
            )
            if payload is not None
            else getattr(api_client, method)(f"{LISTS_URL}{foreign_list.id}/")
        )

        assert response.status_code == 404
        foreign_list.refresh_from_db()
        assert foreign_list.name == "Private list"


class TestListAuthentication:
    @pytest.mark.parametrize(
        ("method", "url", "payload"),
        [
            ("get", LISTS_URL, None),
            ("post", LISTS_URL, {"name": "Work"}),
            ("get", f"{LISTS_URL}1/", None),
            ("put", f"{LISTS_URL}1/", {"name": "Work"}),
            ("patch", f"{LISTS_URL}1/", {"name": "Work"}),
            ("delete", f"{LISTS_URL}1/", None),
        ],
    )
    def test_unauthenticated_requests_are_rejected(self, method, url, payload):
        client = APIClient()

        if payload is None:
            response = getattr(client, method)(url)
        else:
            response = getattr(client, method)(
                url,
                payload,
                format="json",
            )

        assert response.status_code == 401
        assert set(response.data) == {"error"}
