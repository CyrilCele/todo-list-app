"""Tests for server-rendered application pages."""

import pytest
from apps.tasks.models import Task
from apps.todo_lists.models import ToDoList
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

pytestmark = pytest.mark.django_db

User = get_user_model()


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def user():
    return User.objects.create_user(
        email="owner@example.com",
        password="correct-horse-battery",
        first_name="Alex",
        last_name="Morgan",
    )


@pytest.fixture
def other_user():
    return User.objects.create_user(
        email="other@example.com",
        password="correct-horse-battery",
        first_name="Other",
    )


class TestHomePage:
    def test_home_page_is_public(self, client):
        response = client.get(reverse("home"))

        assert response.status_code == 200
        assert "pages/home.html" in [template.name for template in response.templates]

    def test_home_page_is_available_to_authenticated_users(self, client, user):
        client.force_login(user)

        response = client.get(reverse("home"))

        assert response.status_code == 200


class TestDashboard:
    def test_anonymous_user_is_redirected_to_login(self, client):
        response = client.get(reverse("dashboard"))

        assert response.status_code == 302
        assert response.url.startswith(reverse("login"))

    def test_authenticated_user_can_view_dashboard(self, client, user):
        client.force_login(user)

        response = client.get(reverse("dashboard"))

        assert response.status_code == 200
        assert "app/dashboard.html" in [
            template.name for template in response.templates
        ]

    def test_dashboard_displays_correct_task_statistics(self, client, user):
        client.force_login(user)
        todo_list = ToDoList.objects.create(user=user, name="Work")

        Task.objects.create(todo_list=todo_list, text="Open task")
        Task.objects.create(
            todo_list=todo_list,
            text="Completed task",
            is_completed=True,
        )
        Task.objects.create(
            todo_list=todo_list,
            text="Another open task",
        )

        response = client.get(reverse("dashboard"))

        assert response.status_code == 200
        assert response.context["total_tasks"] == 3
        assert response.context["open_tasks"] == 2
        assert response.context["completed_tasks"] == 1
        assert response.context["progress_percent"] == 33

    def test_dashboard_displays_list_progress(self, client, user):
        client.force_login(user)
        todo_list = ToDoList.objects.create(user=user, name="Personal")

        Task.objects.create(
            todo_list=todo_list,
            text="Completed task",
            is_completed=True,
        )
        Task.objects.create(todo_list=todo_list, text="Open task")

        response = client.get(reverse("dashboard"))

        dashboard_list = response.context["lists"].get()

        assert dashboard_list.name == "Personal"
        assert dashboard_list.total_tasks == 2
        assert dashboard_list.completed_tasks == 1

    def test_dashboard_shows_zero_progress_without_tasks(self, client, user):
        client.force_login(user)

        response = client.get(reverse("dashboard"))

        assert response.status_code == 200
        assert response.context["total_tasks"] == 0
        assert response.context["completed_tasks"] == 0
        assert response.context["open_tasks"] == 0
        assert response.context["progress_percent"] == 0

    def test_dashboard_does_not_expose_another_users_data(
        self, client, user, other_user
    ):
        client.force_login(user)

        own_list = ToDoList.objects.create(user=user, name="My private list")
        other_list = ToDoList.objects.create(
            user=other_user,
            name="Another user's private list",
        )

        Task.objects.create(todo_list=own_list, text="My private task")
        Task.objects.create(
            todo_list=other_list,
            text="Another user's private task",
        )

        response = client.get(reverse("dashboard"))

        assert response.status_code == 200
        assert [item.name for item in response.context["lists"]] == ["My private list"]
        assert [item.text for item in response.context["up_next"]] == [
            "My private task"
        ]
        assert b"Another user's private list" not in response.content
        assert b"Another user's private task" not in response.content

    def test_dashboard_limits_up_next_to_five_tasks(self, client, user):
        client.force_login(user)
        todo_list = ToDoList.objects.create(user=user, name="Work")

        for number in range(7):
            Task.objects.create(
                todo_list=todo_list,
                text=f"Task {number}",
            )

        response = client.get(reverse("dashboard"))

        assert response.status_code == 200
        assert len(response.context["up_next"]) == 5


class TestLogout:
    def test_logout_requires_post(self, client, user):
        client.force_login(user)

        response = client.get(reverse("logout"))

        assert response.status_code == 405
        assert "_auth_user_id" in client.session

    def test_logout_ends_authenticated_session(self, client, user):
        client.force_login(user)

        response = client.post(reverse("logout"))

        assert response.status_code == 302
        assert response.url == reverse("home")
        assert "_auth_user_id" not in client.session


class TestLogin:
    def test_login_page_is_public(self, client):
        response = client.get(reverse("login"))

        assert response.status_code == 200
        assert "accounts/login.html" in [
            template.name for template in response.templates
        ]

    def test_valid_credentials_sign_user_in(self, client, user):
        response = client.post(
            reverse("login"),
            {
                "email": user.email,
                "password": "correct-horse-battery",
                "remember_me": "on",
            },
        )

        assert response.status_code == 302
        assert response.url == reverse("dashboard")
        assert client.session["_auth_user_id"] == str(user.pk)

    def test_invalid_credentials_are_rejected(self, client, user):
        response = client.post(
            reverse("login"),
            {
                "email": user.email,
                "password": "incorrect-password",
            },
        )

        assert response.status_code == 200
        assert "_auth_user_id" not in client.session
        assert "Invalid email address or password." in response.content.decode()

    def test_remember_me_unchecked_uses_browser_session(self, client, user):
        response = client.post(
            reverse("login"),
            {
                "email": user.email,
                "password": "correct-horse-battery",
            },
        )

        assert response.status_code == 302
        assert client.session.get_expire_at_browser_close() is True

    def test_authenticated_user_is_redirected_from_login(self, client, user):
        client.force_login(user)

        response = client.get(reverse("login"))

        assert response.status_code == 302
        assert response.url == reverse("dashboard")


class TestRegistration:
    def test_registration_page_is_public(self, client):
        response = client.get(reverse("register"))

        assert response.status_code == 200
        assert "accounts/register.html" in [
            template.name for template in response.templates
        ]

    def test_valid_registration_creates_user_and_signs_them_in(self, client):
        response = client.post(
            reverse("register"),
            {
                "first_name": "Jamie",
                "last_name": "Smith",
                "email": "Jamie@Example.com",
                "password": "correct-horse-battery",
                "confirm_password": "correct-horse-battery",
            },
        )

        assert response.status_code == 302
        assert response.url == reverse("dashboard")

        created_user = User.objects.get(email="jamie@example.com")
        assert created_user.first_name == "Jamie"
        assert created_user.last_name == "Smith"
        assert created_user.check_password("correct-horse-battery")
        assert client.session["_auth_user_id"] == str(created_user.pk)

    def test_duplicate_email_is_rejected_case_insensitively(self, client, user):
        response = client.post(
            reverse("register"),
            {
                "first_name": "Another",
                "last_name": "Person",
                "email": "OWNER@EXAMPLE.COM",
                "password": "correct-horse-battery",
                "confirm_password": "correct-horse-battery",
            },
        )

        assert response.status_code == 200
        assert User.objects.count() == 1
        assert "An account with this email already exists." in (
            response.content.decode()
        )

    def test_password_mismatch_is_rejected(self, client):
        response = client.post(
            reverse("register"),
            {
                "first_name": "Jamie",
                "last_name": "Smith",
                "email": "jamie@example.com",
                "password": "correct-horse-battery",
                "confirm_password": "different-password",
            },
        )

        assert response.status_code == 200
        assert not User.objects.filter(email="jamie@example.com").exists()
        assert "The passwords do not match." in response.content.decode()

    def test_authenticated_user_is_redirected_from_registration(self, client, user):
        client.force_login(user)

        response = client.get(reverse("register"))

        assert response.status_code == 302
        assert response.url == reverse("dashboard")


class TestListAndTaskPages:
    def test_lists_page_requires_authentication(self, client):
        response = client.get(reverse("lists"))

        assert response.status_code == 302
        assert response.url.startswith(reverse("login"))

    def test_lists_page_displays_correct_task_counts(self, client, user):
        client.force_login(user)
        todo_list = ToDoList.objects.create(user=user, name="Work")

        Task.objects.create(todo_list=todo_list, text="Open task")
        Task.objects.create(
            todo_list=todo_list,
            text="Completed task",
            is_completed=True,
        )
        Task.objects.create(todo_list=todo_list, text="Another open task")

        response = client.get(reverse("lists"))

        assert response.status_code == 200
        displayed_list = response.context["lists"].get()
        assert displayed_list.total_tasks == 3
        assert displayed_list.completed_tasks == 1
        assert displayed_list.open_tasks == 2
        assert b"Work" in response.content

    def test_lists_page_does_not_expose_other_users_lists(
        self, client, user, other_user
    ):
        client.force_login(user)
        ToDoList.objects.create(user=user, name="My list")
        ToDoList.objects.create(user=other_user, name="Private list")

        response = client.get(reverse("lists"))

        assert response.status_code == 200
        assert [item.name for item in response.context["lists"]] == ["My list"]
        assert b"Private list" not in response.content

    def test_lists_page_renders_empty_state(self, client, user):
        client.force_login(user)

        response = client.get(reverse("lists"))

        assert response.status_code == 200
        assert b"No lists yet" in response.content

    def test_all_tasks_page_requires_authentication(self, client):
        response = client.get(reverse("all_tasks"))

        assert response.status_code == 302
        assert response.url.startswith(reverse("login"))

    def test_all_tasks_page_displays_only_current_users_tasks(
        self, client, user, other_user
    ):
        client.force_login(user)
        own_list = ToDoList.objects.create(user=user, name="Work")
        other_list = ToDoList.objects.create(user=other_user, name="Private")

        Task.objects.create(todo_list=own_list, text="My task")
        Task.objects.create(todo_list=other_list, text="Other user's task")

        response = client.get(reverse("all_tasks"))

        assert response.status_code == 200
        assert [task.text for task in response.context["tasks"]] == ["My task"]
        assert b"Other user's task" not in response.content

    def test_completed_tasks_page_shows_only_completed_tasks(self, client, user):
        client.force_login(user)
        todo_list = ToDoList.objects.create(user=user, name="Work")

        Task.objects.create(todo_list=todo_list, text="Open task")
        Task.objects.create(
            todo_list=todo_list,
            text="Completed task",
            is_completed=True,
        )

        response = client.get(reverse("completed_tasks"))

        assert response.status_code == 200
        assert response.context["completed_only"] is True
        assert [task.text for task in response.context["tasks"]] == ["Completed task"]
        assert b"Open task" not in response.content

    def test_list_detail_displays_its_tasks(self, client, user):
        client.force_login(user)
        todo_list = ToDoList.objects.create(user=user, name="Personal")
        other_list = ToDoList.objects.create(user=user, name="Work")

        Task.objects.create(todo_list=todo_list, text="Personal task")
        Task.objects.create(todo_list=other_list, text="Work task")

        response = client.get(reverse("list_detail", args=[todo_list.pk]))

        assert response.status_code == 200
        assert response.context["todo_list"] == todo_list
        assert [task.text for task in response.context["tasks"]] == ["Personal task"]
        assert b"Work task" not in response.content

    def test_list_detail_does_not_expose_another_users_list(
        self, client, user, other_user
    ):
        client.force_login(user)
        private_list = ToDoList.objects.create(
            user=other_user,
            name="Private list",
        )

        response = client.get(reverse("list_detail", args=[private_list.pk]))

        assert response.status_code == 404

    def test_list_detail_renders_empty_state(self, client, user):
        client.force_login(user)
        todo_list = ToDoList.objects.create(user=user, name="Empty list")

        response = client.get(reverse("list_detail", args=[todo_list.pk]))

        assert response.status_code == 200
        assert b"This list is empty" in response.content
