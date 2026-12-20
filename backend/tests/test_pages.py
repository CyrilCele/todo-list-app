"""Tests for server-rendered application pages."""

import pytest
from allauth.account.models import EmailAddress
from apps.tasks.models import Task
from apps.todo_lists.models import ToDoList
from django.contrib.auth import get_user_model
from django.test import Client, override_settings
from django.urls import reverse

pytestmark = pytest.mark.django_db

User = get_user_model()


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def user():
    user = User.objects.create_user(
        email="owner@example.com",
        password="correct-horse-battery",
        first_name="Alex",
        last_name="Morgan",
    )
    EmailAddress.objects.create(
        user=user,
        email=user.email,
        primary=True,
        verified=True,
    )
    return user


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

    def test_authenticated_user_is_redirected_to_dashboard(self, client, user):
        client.force_login(user)

        response = client.get(reverse("home"))

        assert response.status_code == 302
        assert response.url == reverse("dashboard")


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

    def test_dashboard_renders_list_reordering_for_multiple_lists(self, client, user):
        client.force_login(user)
        ToDoList.objects.create(user=user, name="First")
        ToDoList.objects.create(user=user, name="Second")

        response = client.get(reverse("dashboard"))

        assert response.status_code == 200
        assert b'id="list-grid"' in response.content
        assert b'id="rearrange-lists"' in response.content
        assert b'data-list-id="' in response.content
        assert b"/static/js/lists.js" in response.content

    def test_dashboard_hides_reordering_for_a_single_list(self, client, user):
        client.force_login(user)
        ToDoList.objects.create(user=user, name="Only list")

        response = client.get(reverse("dashboard"))

        assert response.status_code == 200
        assert b'id="list-grid"' in response.content
        assert b'id="rearrange-lists"' not in response.content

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

    def test_dashboard_shows_open_and_recently_completed_tasks_with_toggles(
        self, client, user
    ):
        client.force_login(user)
        todo_list = ToDoList.objects.create(user=user, name="Work")
        Task.objects.create(todo_list=todo_list, text="Open task")
        Task.objects.create(
            todo_list=todo_list,
            text="Completed task",
            is_completed=True,
        )

        response = client.get(reverse("dashboard"))

        assert response.status_code == 200
        assert [task.text for task in response.context["up_next"]] == ["Open task"]
        assert [task.text for task in response.context["recently_completed"]] == [
            "Completed task"
        ]
        assert b"data-dashboard-toggle" in response.content
        assert b"Mark Open task complete" in response.content
        assert b"Reopen Completed task" in response.content
        assert b"Recently completed" in response.content
        assert b"/static/js/dashboard.js" in response.content


class TestDashboardTaskOrdering:
    def test_up_next_prioritises_priority_tasks_over_newer_tasks(self, client, user):
        client.force_login(user)
        todo_list = ToDoList.objects.create(user=user, name="Work")

        Task.objects.create(todo_list=todo_list, text="Ordinary task")
        Task.objects.create(
            todo_list=todo_list,
            text="Priority task",
            priority=True,
        )

        response = client.get(reverse("dashboard"))

        assert response.status_code == 200
        assert [task.text for task in response.context["up_next"]] == [
            "Priority task",
            "Ordinary task",
        ]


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

    def test_nonexistent_email_is_rejected(self, client):
        response = client.post(
            reverse("login"),
            {
                "email": "unknown@example.com",
                "password": "correct-horse-battery",
            },
        )

        assert response.status_code == 200
        assert "No account exists with this email address." in (
            response.content.decode()
        )

    def test_unverified_email_cannot_sign_in(self, client):
        User.objects.create_user(
            email="unverified@example.com",
            password="correct-horse-battery",
        )

        response = client.post(
            reverse("login"),
            {
                "email": "unverified@example.com",
                "password": "correct-horse-battery",
            },
        )

        assert response.status_code == 200
        assert "_auth_user_id" not in client.session
        assert "verify your email address" in response.content.decode().lower()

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
        assert "Incorrect password. Please try again." in response.content.decode()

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

    def test_valid_registration_creates_unverified_user(self, client):
        response = client.post(
            reverse("register"),
            {
                "first_name": "Jamie",
                "last_name": "Smith",
                "email": "Jamie@Example.com",
                "password": "Correct-Horse-42!",
                "confirm_password": "Correct-Horse-42!",
            },
        )

        assert response.status_code == 302
        assert response.url == reverse("account_email_verification_sent")

        created_user = User.objects.get(email="jamie@example.com")
        assert created_user.first_name == "Jamie"
        assert created_user.last_name == "Smith"
        assert created_user.check_password("Correct-Horse-42!")
        assert not EmailAddress.objects.get(user=created_user).verified
        assert "_auth_user_id" not in client.session

    def test_duplicate_email_is_rejected_case_insensitively(self, client, user):
        response = client.post(
            reverse("register"),
            {
                "first_name": "Another",
                "last_name": "Person",
                "email": "OWNER@EXAMPLE.COM",
                "password": "Correct-Horse-42!",
                "confirm_password": "Correct-Horse-42!",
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
                "password": "Correct-Horse-42!",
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


class TestGoogleAuthentication:
    @pytest.mark.parametrize("page_name", ["login", "register"])
    def test_google_sign_in_button_is_shown_when_configured(self, client, page_name):
        provider_settings = {
            "google": {
                "APP": {
                    "client_id": "test-client-id",
                    "secret": "test-client-secret",
                    "key": "",
                },
                "SCOPE": ["profile", "email"],
            }
        }

        with override_settings(
            GOOGLE_CLIENT_ID="test-client-id",
            GOOGLE_CLIENT_SECRET="test-client-secret",
            SOCIALACCOUNT_PROVIDERS=provider_settings,
        ):
            response = client.get(reverse(page_name))

        assert response.status_code == 200
        assert b"Continue with Google" in response.content
        assert b"/accounts/google/login/" in response.content

    @pytest.mark.parametrize("page_name", ["login", "register"])
    def test_google_sign_in_button_is_hidden_without_credentials(
        self, client, page_name
    ):
        with override_settings(
            GOOGLE_CLIENT_ID="",
            GOOGLE_CLIENT_SECRET="",
        ):
            response = client.get(reverse(page_name))

        assert response.status_code == 200
        assert b"Continue with Google" not in response.content

    def test_google_sign_in_starts_oauth_with_post(self, client):
        provider_settings = {
            "google": {
                "APP": {
                    "client_id": "test-client-id",
                    "secret": "test-client-secret",
                    "key": "",
                },
                "SCOPE": ["profile", "email"],
            }
        }

        with override_settings(SOCIALACCOUNT_PROVIDERS=provider_settings):
            response = client.post("/accounts/google/login/")

        assert response.status_code == 302
        assert response.url.startswith("https://accounts.google.com/")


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

    def test_lists_page_renders_reordering_for_multiple_lists(self, client, user):
        client.force_login(user)
        ToDoList.objects.create(user=user, name="First")
        ToDoList.objects.create(user=user, name="Second")

        response = client.get(reverse("lists"))

        assert response.status_code == 200
        assert b'id="list-grid"' in response.content
        assert b'id="rearrange-lists"' in response.content
        assert b'data-list-id="' in response.content
        assert b"/static/js/lists.js" in response.content

    def test_lists_page_hides_reordering_for_a_single_list(self, client, user):
        client.force_login(user)
        ToDoList.objects.create(user=user, name="Only list")

        response = client.get(reverse("lists"))

        assert response.status_code == 200
        assert b'id="list-grid"' in response.content
        assert b'id="rearrange-lists"' not in response.content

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


class TestPreferencesAndSettings:
    @pytest.mark.parametrize("page_name", ["preferences", "settings"])
    def test_pages_require_authentication(self, client, page_name):
        response = client.get(reverse(page_name))

        assert response.status_code == 302
        assert response.url.startswith(reverse("login"))

    def test_preferences_page_renders_for_authenticated_user(self, client, user):
        client.force_login(user)

        response = client.get(reverse("preferences"))

        assert response.status_code == 200
        assert "app/preferences.html" in [
            template.name for template in response.templates
        ]
        assert b"Appearance" in response.content
        assert b"preference-swatches" in response.content
        assert b"preferences.js" in response.content

    def test_settings_page_renders_account_details(self, client, user):
        client.force_login(user)

        response = client.get(reverse("settings"))

        assert response.status_code == 200
        assert "app/settings.html" in [template.name for template in response.templates]
        assert b"profile-first-name" in response.content
        assert b"profile-last-name" in response.content
        assert b"Alex" in response.content
        assert b"Morgan" in response.content
        assert b"owner@example.com" in response.content
        assert b"readonly" in response.content
        assert b"settings-email" in response.content
        assert b"settings-push" in response.content

    def test_application_navigation_links_to_both_pages(self, client, user):
        client.force_login(user)

        response = client.get(reverse("dashboard"))

        assert response.status_code == 200
        html = response.content.decode()
        assert f'<a class="nav-item" href="{reverse("preferences")}">' in html
        assert f'<a class="nav-item" href="{reverse("settings")}">' in html


class TestServiceWorker:
    def test_service_worker_is_public_and_root_scoped(self, client):
        response = client.get(reverse("service-worker"))

        assert response.status_code == 200
        assert response["Content-Type"].startswith("application/javascript")
        assert response["Service-Worker-Allowed"] == "/"
        assert response["Cache-Control"] == "no-cache"
        assert b'self.addEventListener("push"' in response.content
        assert b'self.addEventListener("notificationclick"' in response.content


class TestGlobalSearch:
    def test_dashboard_renders_accessible_global_search(self, client, user):
        client.force_login(user)

        response = client.get(reverse("dashboard"))

        assert response.status_code == 200
        assert b'id="global-search"' in response.content
        assert b'id="global-task-search"' in response.content
        assert b'role="combobox"' in response.content
        assert b'aria-autocomplete="list"' in response.content
        assert b'aria-controls="global-search-options"' in response.content
        assert b'id="global-search-results"' in response.content
        assert b'id="global-search-heading"' in response.content
        assert b'id="global-search-options"' in response.content
        assert b'role="listbox"' in response.content
        assert b'aria-label="Task search results"' in response.content
        assert b'id="global-search-status"' in response.content
        assert b'role="status"' in response.content
        assert b'aria-live="polite"' in response.content
        assert b"/static/js/search.js" in response.content


class TestTaskPageStatistics:
    def test_all_tasks_page_displays_open_completed_and_priority_counts(
        self, client, user
    ):
        client.force_login(user)
        todo_list = ToDoList.objects.create(user=user, name="Work")

        Task.objects.create(todo_list=todo_list, text="Open priority", priority=True)
        Task.objects.create(todo_list=todo_list, text="Open ordinary")
        Task.objects.create(
            todo_list=todo_list,
            text="Completed priority",
            priority=True,
            is_completed=True,
        )

        response = client.get(reverse("all_tasks"))

        assert response.status_code == 200
        assert response.context["task_stats"] == {
            "open": 2,
            "completed": 1,
            "priority": 1,
        }

    def test_completed_page_counts_only_completed_tasks(self, client, user):
        client.force_login(user)
        todo_list = ToDoList.objects.create(user=user, name="Work")
        Task.objects.create(todo_list=todo_list, text="Open task")
        Task.objects.create(
            todo_list=todo_list,
            text="Completed task",
            is_completed=True,
            priority=True,
        )

        response = client.get(reverse("completed_tasks"))

        assert response.status_code == 200
        assert response.context["task_stats"] == {
            "open": 0,
            "completed": 1,
            "priority": 0,
        }

    def test_list_detail_displays_statistics_for_that_list_only(self, client, user):
        client.force_login(user)
        todo_list = ToDoList.objects.create(user=user, name="Work")
        other_list = ToDoList.objects.create(user=user, name="Personal")

        Task.objects.create(todo_list=todo_list, text="Priority", priority=True)
        Task.objects.create(
            todo_list=other_list,
            text="Other list task",
            is_completed=True,
        )

        response = client.get(reverse("list_detail", args=[todo_list.pk]))

        assert response.status_code == 200
        assert response.context["task_stats"] == {
            "open": 1,
            "completed": 0,
            "priority": 1,
        }


class TestTaskDeletionDialog:
    def test_all_tasks_page_renders_accessible_deletion_dialog(self, client, user):
        client.force_login(user)

        response = client.get(reverse("all_tasks"))

        assert response.status_code == 200
        assert b'<dialog id="task-delete-dialog"' in response.content
        assert b'aria-labelledby="task-delete-title"' in response.content
        assert b'id="task-delete-message"' in response.content
        assert b'id="task-delete-feedback"' in response.content
        assert b"data-close-task-delete" in response.content
        assert b'id="confirm-delete-task"' in response.content
        assert b"Delete task" in response.content
