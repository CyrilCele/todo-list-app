"""Tests for the task API."""

import pytest
from apps.tasks.models import Reminder, Task
from apps.todo_lists.models import ToDoList
from django.contrib.auth import get_user_model
from django.utils import timezone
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
            "priority",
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

    def test_create_task_with_priority(self, api_client, todo_list):
        response = api_client.post(
            TASKS_URL.format(list_id=todo_list.id),
            {"text": "Urgent task", "priority": True},
            format="json",
        )

        assert response.status_code == 201
        task = Task.objects.get()
        assert task.priority is True
        assert response.data["priority"] is True

    def test_update_task_priority(self, api_client, todo_list, task):
        response = api_client.patch(
            f"{TASKS_URL.format(list_id=todo_list.id)}{task.id}/",
            {"priority": True},
            format="json",
        )

        assert response.status_code == 200
        task.refresh_from_db()
        assert task.priority is True

    def test_completing_task_cancels_pending_reminder_channels(
        self, api_client, todo_list, task
    ):
        reminder = Reminder.objects.create(
            task=task,
            scheduled_at=timezone.now(),
            send_push=True,
            send_email=True,
        )

        response = api_client.patch(
            f"{TASKS_URL.format(list_id=todo_list.id)}{task.id}/",
            {"is_completed": True},
            format="json",
        )

        assert response.status_code == 200
        reminder.refresh_from_db()
        assert reminder.push_status == Reminder.DeliveryStatus.CANCELLED
        assert reminder.email_status == Reminder.DeliveryStatus.CANCELLED
        assert reminder.push_next_attempt_at is None
        assert reminder.email_next_attempt_at is None

    def test_completing_task_preserves_sent_and_failed_reminder_channels(
        self, api_client, todo_list, task
    ):
        reminder = Reminder.objects.create(
            task=task,
            scheduled_at=timezone.now(),
            send_push=True,
            send_email=True,
            push_status=Reminder.DeliveryStatus.SENT,
            email_status=Reminder.DeliveryStatus.FAILED,
        )

        response = api_client.patch(
            f"{TASKS_URL.format(list_id=todo_list.id)}{task.id}/",
            {"is_completed": True},
            format="json",
        )

        assert response.status_code == 200
        reminder.refresh_from_db()
        assert reminder.push_status == Reminder.DeliveryStatus.SENT
        assert reminder.email_status == Reminder.DeliveryStatus.FAILED

    def test_reopening_task_does_not_reactivate_cancelled_reminder(
        self, api_client, todo_list, task
    ):
        task.is_completed = True
        task.save()
        reminder = Reminder.objects.create(
            task=task,
            scheduled_at=timezone.now(),
            send_push=True,
            send_email=True,
            push_status=Reminder.DeliveryStatus.CANCELLED,
            email_status=Reminder.DeliveryStatus.CANCELLED,
        )

        response = api_client.patch(
            f"{TASKS_URL.format(list_id=todo_list.id)}{task.id}/",
            {"is_completed": False},
            format="json",
        )

        assert response.status_code == 200
        reminder.refresh_from_db()
        assert reminder.push_status == Reminder.DeliveryStatus.CANCELLED
        assert reminder.email_status == Reminder.DeliveryStatus.CANCELLED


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


class TestReminderAPI:
    def reminder_url(self, todo_list, task):
        return f"{TASKS_URL.format(list_id=todo_list.id)}{task.id}/reminder/"

    def future_schedule(self):
        return (timezone.now() + timezone.timedelta(days=1)).isoformat()

    def test_create_reminder(self, api_client, todo_list, task):
        response = api_client.put(
            self.reminder_url(todo_list, task),
            {
                "scheduled_at": self.future_schedule(),
                "send_push": True,
                "send_email": True,
            },
            format="json",
        )

        assert response.status_code == 201
        reminder = Reminder.objects.get(task=task)
        assert reminder.send_push is True
        assert reminder.send_email is True
        assert reminder.push_status == Reminder.DeliveryStatus.PENDING
        assert reminder.email_status == Reminder.DeliveryStatus.PENDING

    def test_create_email_only_reminder(self, api_client, todo_list, task):
        response = api_client.put(
            self.reminder_url(todo_list, task),
            {"scheduled_at": self.future_schedule(), "send_email": True},
            format="json",
        )

        assert response.status_code == 201
        reminder = Reminder.objects.get(task=task)
        assert reminder.push_status == Reminder.DeliveryStatus.CANCELLED
        assert reminder.email_status == Reminder.DeliveryStatus.PENDING

    def test_retrieve_reminder(self, api_client, todo_list, task):
        reminder = Reminder.objects.create(
            task=task,
            scheduled_at=timezone.now() + timezone.timedelta(days=1),
        )

        response = api_client.get(self.reminder_url(todo_list, task))

        assert response.status_code == 200
        assert response.data["id"] == reminder.id

    def test_retrieve_missing_reminder_returns_404(self, api_client, todo_list, task):
        response = api_client.get(self.reminder_url(todo_list, task))

        assert response.status_code == 404

    def test_replace_reminder_resets_delivery_tracking(
        self, api_client, todo_list, task
    ):
        reminder = Reminder.objects.create(
            task=task,
            scheduled_at=timezone.now() + timezone.timedelta(days=1),
            push_attempts=2,
            email_attempts=1,
            push_last_error="Previous delivery failed",
            email_last_error="Previous email failed",
        )

        response = api_client.put(
            self.reminder_url(todo_list, task),
            {
                "scheduled_at": self.future_schedule(),
                "send_push": True,
                "send_email": False,
            },
            format="json",
        )

        assert response.status_code == 200
        reminder.refresh_from_db()
        assert reminder.push_attempts == 0
        assert reminder.email_attempts == 0
        assert reminder.push_last_error == ""
        assert reminder.email_last_error == ""
        assert reminder.push_status == Reminder.DeliveryStatus.PENDING
        assert reminder.email_status == Reminder.DeliveryStatus.CANCELLED

    def test_delete_reminder(self, api_client, todo_list, task):
        Reminder.objects.create(
            task=task,
            scheduled_at=timezone.now() + timezone.timedelta(days=1),
        )

        response = api_client.delete(self.reminder_url(todo_list, task))

        assert response.status_code == 204
        assert Reminder.objects.filter(task=task).exists() is False

    def test_reject_past_schedule(self, api_client, todo_list, task):
        response = api_client.put(
            self.reminder_url(todo_list, task),
            {
                "scheduled_at": (
                    timezone.now() - timezone.timedelta(days=1)
                ).isoformat(),
                "send_email": True,
            },
            format="json",
        )

        assert response.status_code == 400
        assert Reminder.objects.count() == 0

    def test_reject_no_delivery_channels(self, api_client, todo_list, task):
        response = api_client.put(
            self.reminder_url(todo_list, task),
            {
                "scheduled_at": self.future_schedule(),
                "send_push": False,
                "send_email": False,
            },
            format="json",
        )

        assert response.status_code == 400
        assert Reminder.objects.count() == 0

    def test_completed_task_cannot_receive_reminder(self, api_client, todo_list, task):
        task.is_completed = True
        task.save()

        response = api_client.put(
            self.reminder_url(todo_list, task),
            {
                "scheduled_at": self.future_schedule(),
                "send_email": True,
            },
            format="json",
        )

        assert response.status_code == 400
        assert Reminder.objects.count() == 0

    def test_user_cannot_access_another_users_reminder(self, api_client, other_list):
        other_task = Task.objects.create(
            todo_list=other_list,
            text="Private task",
        )
        Reminder.objects.create(
            task=other_task,
            scheduled_at=timezone.now() + timezone.timedelta(days=1),
        )

        response = api_client.get(self.reminder_url(other_list, other_task))

        assert response.status_code == 404

    def test_user_cannot_create_reminder_for_another_users_task(
        self, api_client, other_list
    ):
        other_task = Task.objects.create(
            todo_list=other_list,
            text="Private task",
        )

        response = api_client.put(
            self.reminder_url(other_list, other_task),
            {
                "scheduled_at": self.future_schedule(),
                "send_email": True,
            },
            format="json",
        )

        assert response.status_code == 404
        assert Reminder.objects.count() == 0


class TestTaskSearch:
    url = "/api/v1/tasks/search/"

    def test_search_matches_tasks_across_owned_lists(
        self, api_client, todo_list, second_list
    ):
        first = Task.objects.create(todo_list=todo_list, text="Prepare weekly report")
        second = Task.objects.create(
            todo_list=second_list,
            text="Review weekly report",
            priority=True,
        )
        Task.objects.create(todo_list=todo_list, text="Buy groceries")

        response = api_client.get(self.url, {"q": "weekly report"})

        assert response.status_code == 200
        assert {item["id"] for item in response.data} == {first.id, second.id}
        result = next(item for item in response.data if item["id"] == second.id)
        assert result["list_id"] == second_list.id
        assert result["list_name"] == "Work"
        assert result["priority"] is True

    def test_search_is_case_insensitive(self, api_client, task):
        response = api_client.get(self.url, {"q": "BUY MILK"})

        assert response.status_code == 200
        assert [item["id"] for item in response.data] == [task.id]

    def test_search_does_not_expose_other_users_tasks(self, api_client, other_list):
        private_task = Task.objects.create(
            todo_list=other_list,
            text="Confidential project",
        )

        response = api_client.get(self.url, {"q": "Confidential"})

        assert response.status_code == 200
        assert response.data == []
        assert Task.objects.filter(pk=private_task.pk).exists()

    def test_empty_search_returns_empty_array(self, api_client, task):
        response = api_client.get(self.url, {"q": "   "})

        assert response.status_code == 200
        assert response.data == []

    def test_search_limits_results_to_twenty(self, api_client, todo_list):
        for number in range(25):
            Task.objects.create(
                todo_list=todo_list,
                text=f"Matching task {number}",
            )

        response = api_client.get(self.url, {"q": "Matching"})

        assert response.status_code == 200
        assert len(response.data) == 20

    def test_search_rejects_overlong_query(self, api_client):
        response = api_client.get(self.url, {"q": "x" * 121})

        assert response.status_code == 400

    def test_search_requires_authentication(self):
        from rest_framework.test import APIClient

        response = APIClient().get(self.url, {"q": "task"})

        assert response.status_code == 401
