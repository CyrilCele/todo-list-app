"""Tests for scheduled Web Push reminder delivery."""

from datetime import timedelta
from email.utils import format_datetime
from types import SimpleNamespace

import pytest
from apps.accounts.models import PushSubscription
from apps.tasks.models import Reminder, Task
from apps.tasks.services.reminder_push import (
    MAX_ATTEMPTS,
    RETRY_DELAYS,
    _parse_retry_after,
    deliver_reminder_push,
)
from apps.todo_lists.models import ToDoList
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone
from pywebpush import WebPushException
from requests.exceptions import RequestException

pytestmark = pytest.mark.django_db

User = get_user_model()


@pytest.fixture
def user():
    return User.objects.create_user(
        email="push-owner@example.com",
        password="correct-horse-battery",
        push_notifications_enabled=True,
    )


@pytest.fixture
def reminder(user):
    todo_list = ToDoList.objects.create(user=user, name="Work")
    task = Task.objects.create(todo_list=todo_list, text="Finish report")

    return Reminder.objects.create(
        task=task,
        scheduled_at=timezone.now() - timedelta(minutes=1),
        send_push=True,
        send_email=False,
        push_status=Reminder.DeliveryStatus.PENDING,
        email_status=Reminder.DeliveryStatus.CANCELLED,
    )


@pytest.fixture
def subscription(user):
    return PushSubscription.objects.create(
        user=user,
        endpoint="https://push.example.com/subscription/1",
        p256dh="test-public-key",
        auth="test-auth-secret",
        user_agent="Test browser",
    )


@pytest.fixture(autouse=True)
def vapid_configuration(monkeypatch):
    monkeypatch.setattr(
        "apps.tasks.services.reminder_push.get_vapid_private_key",
        lambda: "test-vapid-key",
    )
    monkeypatch.setattr(
        "apps.tasks.services.reminder_push.get_vapid_subject",
        lambda: "mailto:test@example.com",
    )


def successful_push(**kwargs):
    return None


class TestReminderPushDelivery:
    def test_successful_delivery(self, reminder, subscription, monkeypatch):
        calls = []

        def send_push(**kwargs):
            calls.append(kwargs)

        monkeypatch.setattr(
            "apps.tasks.services.reminder_push.webpush",
            send_push,
        )

        result = deliver_reminder_push(reminder.pk)

        reminder.refresh_from_db()

        assert result is True
        assert len(calls) == 1
        assert calls[0]["subscription_info"]["endpoint"] == subscription.endpoint
        assert calls[0]["vapid_private_key"] == "test-vapid-key"
        assert reminder.push_status == Reminder.DeliveryStatus.SENT
        assert reminder.push_attempts == 1
        assert reminder.push_sent_at is not None
        assert reminder.push_last_error == ""

    def test_successful_delivery_is_not_repeated(
        self, reminder, subscription, monkeypatch
    ):
        calls = []

        monkeypatch.setattr(
            "apps.tasks.services.reminder_push.webpush",
            lambda **kwargs: calls.append(kwargs),
        )

        assert deliver_reminder_push(reminder.pk) is True
        assert deliver_reminder_push(reminder.pk) is False

        reminder.refresh_from_db()

        assert len(calls) == 1
        assert reminder.push_attempts == 1

    def test_multiple_subscriptions_are_notified(
        self, reminder, subscription, user, monkeypatch
    ):
        second = PushSubscription.objects.create(
            user=user,
            endpoint="https://push.example.com/subscription/2",
            p256dh="second-public-key",
            auth="second-auth-secret",
        )
        endpoints = []

        def send_push(**kwargs):
            endpoints.append(kwargs["subscription_info"]["endpoint"])

        monkeypatch.setattr(
            "apps.tasks.services.reminder_push.webpush",
            send_push,
        )

        assert deliver_reminder_push(reminder.pk) is True

        assert set(endpoints) == {subscription.endpoint, second.endpoint}

    def test_expired_subscription_is_removed(self, reminder, subscription, monkeypatch):
        response = SimpleNamespace(status_code=410, text="Gone")

        def expired_push(**kwargs):
            raise WebPushException("Subscription expired", response=response)

        monkeypatch.setattr(
            "apps.tasks.services.reminder_push.webpush",
            expired_push,
        )

        assert deliver_reminder_push(reminder.pk) is False

        reminder.refresh_from_db()

        assert not PushSubscription.objects.filter(pk=subscription.pk).exists()
        assert reminder.push_status == Reminder.DeliveryStatus.CANCELLED
        assert reminder.push_attempts == 1

    def test_successful_subscription_wins_over_expired_subscription(
        self, reminder, subscription, user, monkeypatch
    ):
        second = PushSubscription.objects.create(
            user=user,
            endpoint="https://push.example.com/subscription/2",
            p256dh="second-public-key",
            auth="second-auth-secret",
        )

        def send_push(**kwargs):
            if kwargs["subscription_info"]["endpoint"] == subscription.endpoint:
                raise WebPushException(
                    "Subscription expired",
                    response=SimpleNamespace(status_code=410, text="Gone"),
                )

        monkeypatch.setattr(
            "apps.tasks.services.reminder_push.webpush",
            send_push,
        )

        assert deliver_reminder_push(reminder.pk) is True

        reminder.refresh_from_db()

        assert reminder.push_status == Reminder.DeliveryStatus.SENT
        assert not PushSubscription.objects.filter(pk=subscription.pk).exists()
        assert PushSubscription.objects.filter(pk=second.pk).exists()

    def test_transient_failure_schedules_retry(
        self, reminder, subscription, monkeypatch
    ):
        def fail_push(**kwargs):
            raise WebPushException(
                "Push service unavailable",
                response=SimpleNamespace(status_code=503, text="Unavailable"),
            )

        monkeypatch.setattr(
            "apps.tasks.services.reminder_push.webpush",
            fail_push,
        )

        assert deliver_reminder_push(reminder.pk) is False

        reminder.refresh_from_db()

        assert reminder.push_status == Reminder.DeliveryStatus.PENDING
        assert reminder.push_attempts == 1
        assert reminder.push_next_attempt_at is not None
        assert reminder.push_last_error
        assert reminder.push_next_attempt_at >= (
            reminder.push_last_attempt_at + RETRY_DELAYS[0]
        )

    def test_network_failure_schedules_retry(self, reminder, subscription, monkeypatch):
        def fail_push(**kwargs):
            raise RequestException("Network unavailable")

        monkeypatch.setattr(
            "apps.tasks.services.reminder_push.webpush",
            fail_push,
        )

        assert deliver_reminder_push(reminder.pk) is False

        reminder.refresh_from_db()

        assert reminder.push_status == Reminder.DeliveryStatus.PENDING
        assert reminder.push_attempts == 1
        assert "Network unavailable" in reminder.push_last_error

    def test_four_failed_attempts_mark_delivery_failed(
        self, reminder, subscription, monkeypatch
    ):
        def fail_push(**kwargs):
            raise WebPushException(
                "Push service unavailable",
                response=SimpleNamespace(status_code=503, text="Unavailable"),
            )

        monkeypatch.setattr(
            "apps.tasks.services.reminder_push.webpush",
            fail_push,
        )

        for attempt in range(MAX_ATTEMPTS):
            reminder.refresh_from_db()

            if attempt:
                reminder.push_next_attempt_at = timezone.now() - timedelta(seconds=1)
                reminder.save(update_fields=["push_next_attempt_at"])

            assert deliver_reminder_push(reminder.pk) is False

        reminder.refresh_from_db()

        assert reminder.push_attempts == MAX_ATTEMPTS
        assert reminder.push_status == Reminder.DeliveryStatus.FAILED
        assert reminder.push_next_attempt_at is None
        assert "Push service unavailable" in reminder.push_last_error

    def test_disabled_push_preference_cancels_channel(
        self, reminder, user, subscription, monkeypatch
    ):
        user.push_notifications_enabled = False
        user.save(update_fields=["push_notifications_enabled"])

        monkeypatch.setattr(
            "apps.tasks.services.reminder_push.webpush",
            successful_push,
        )

        assert deliver_reminder_push(reminder.pk) is False

        reminder.refresh_from_db()

        assert reminder.push_status == Reminder.DeliveryStatus.CANCELLED
        assert reminder.push_attempts == 0

    def test_completed_task_cancels_channel(self, reminder, subscription, monkeypatch):
        reminder.task.is_completed = True
        reminder.task.save(update_fields=["is_completed"])

        monkeypatch.setattr(
            "apps.tasks.services.reminder_push.webpush",
            successful_push,
        )

        assert deliver_reminder_push(reminder.pk) is False

        reminder.refresh_from_db()

        assert reminder.push_status == Reminder.DeliveryStatus.CANCELLED
        assert reminder.push_attempts == 0

    def test_future_reminder_is_not_sent(self, reminder, subscription, monkeypatch):
        reminder.scheduled_at = timezone.now() + timedelta(hours=1)
        reminder.save(update_fields=["scheduled_at"])

        monkeypatch.setattr(
            "apps.tasks.services.reminder_push.webpush",
            successful_push,
        )

        assert deliver_reminder_push(reminder.pk) is False

        reminder.refresh_from_db()

        assert reminder.push_attempts == 0
        assert reminder.push_status == Reminder.DeliveryStatus.PENDING

    def test_missing_subscription_cancels_channel(self, reminder, monkeypatch):
        monkeypatch.setattr(
            "apps.tasks.services.reminder_push.webpush",
            successful_push,
        )

        assert deliver_reminder_push(reminder.pk) is False

        reminder.refresh_from_db()

        assert reminder.push_status == Reminder.DeliveryStatus.CANCELLED
        assert reminder.push_attempts == 1
        assert "No active push subscriptions" in reminder.push_last_error

    def test_missing_vapid_configuration_schedules_retry(
        self, reminder, subscription, monkeypatch
    ):
        def missing_key():
            raise ImproperlyConfigured("VAPID key is missing")

        monkeypatch.setattr(
            "apps.tasks.services.reminder_push.get_vapid_private_key",
            missing_key,
        )

        assert deliver_reminder_push(reminder.pk) is False

        reminder.refresh_from_db()

        assert reminder.push_status == Reminder.DeliveryStatus.PENDING
        assert reminder.push_attempts == 1
        assert "VAPID key is missing" in reminder.push_last_error

    def test_active_lease_prevents_duplicate_attempt(
        self, reminder, subscription, monkeypatch
    ):
        calls = []

        def send_once(**kwargs):
            reminder.refresh_from_db()

            assert reminder.push_next_attempt_at > timezone.now()
            assert deliver_reminder_push(reminder.pk) is False
            calls.append(kwargs)

        monkeypatch.setattr(
            "apps.tasks.services.reminder_push.webpush",
            send_once,
        )

        assert deliver_reminder_push(reminder.pk) is True

        reminder.refresh_from_db()

        assert len(calls) == 1
        assert reminder.push_attempts == 1
        assert reminder.push_status == Reminder.DeliveryStatus.SENT

    def test_push_only_reminder_does_not_change_email_status(
        self, reminder, subscription, monkeypatch
    ):
        monkeypatch.setattr(
            "apps.tasks.services.reminder_push.webpush",
            successful_push,
        )

        assert deliver_reminder_push(reminder.pk) is True

        reminder.refresh_from_db()

        assert reminder.push_status == Reminder.DeliveryStatus.SENT
        assert reminder.email_status == Reminder.DeliveryStatus.CANCELLED
        assert reminder.email_attempts == 0

    @pytest.mark.parametrize("status_code", [429, 503])
    def test_provider_retry_after_is_respected(
        self, reminder, subscription, monkeypatch, status_code
    ):
        retry_after = "120"

        def fail_push(**kwargs):
            raise WebPushException(
                "Provider temporarily unavailable",
                response=SimpleNamespace(
                    status_code=status_code,
                    text="Temporary failure",
                    headers={"Retry-After": retry_after},
                ),
            )

        monkeypatch.setattr(
            "apps.tasks.services.reminder_push.webpush",
            fail_push,
        )

        before = timezone.now()
        assert deliver_reminder_push(reminder.pk) is False
        after = timezone.now()

        reminder.refresh_from_db()

        assert reminder.push_status == Reminder.DeliveryStatus.PENDING
        assert reminder.push_next_attempt_at >= before + timedelta(seconds=120)
        assert reminder.push_next_attempt_at <= after + timedelta(seconds=120)

    def test_bad_request_does_not_delete_subscription(
        self, reminder, subscription, monkeypatch
    ):
        def fail_push(**kwargs):
            raise WebPushException(
                "Invalid push request",
                response=SimpleNamespace(
                    status_code=400,
                    text="Bad Request",
                    headers={},
                ),
            )

        monkeypatch.setattr(
            "apps.tasks.services.reminder_push.webpush",
            fail_push,
        )

        assert deliver_reminder_push(reminder.pk) is False

        reminder.refresh_from_db()

        assert PushSubscription.objects.filter(pk=subscription.pk).exists()
        assert reminder.push_status == Reminder.DeliveryStatus.FAILED
        assert reminder.push_attempts == 1
        assert "Invalid push request" in reminder.push_last_error
        assert reminder.push_next_attempt_at is None

    def test_retry_after_http_date_is_parsed(self):
        now = timezone.now()
        expected = now + timedelta(minutes=3)
        header = format_datetime(expected)

        result = _parse_retry_after(header, now)

        assert result is not None
        assert abs((result - expected).total_seconds()) < 1

    def test_retry_after_past_http_date_returns_now(self):
        now = timezone.now()
        past = now - timedelta(minutes=2)

        result = _parse_retry_after(format_datetime(past), now)

        assert result == now

    @pytest.mark.parametrize("header", [None, "", "invalid", "-30"])
    def test_invalid_retry_after_returns_none(self, header):
        assert _parse_retry_after(header, timezone.now()) is None
