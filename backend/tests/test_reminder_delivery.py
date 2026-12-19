"""Tests for scheduled reminder email delivery."""

from datetime import timedelta
from smtplib import SMTPException

import pytest
from apps.tasks.models import Reminder, Task
from apps.tasks.services.reminder_email import (
    MAX_ATTEMPTS,
    RETRY_DELAYS,
    deliver_reminder_email,
)
from apps.todo_lists.models import ToDoList
from django.contrib.auth import get_user_model
from django.core import mail
from django.utils import timezone

pytestmark = pytest.mark.django_db

User = get_user_model()


@pytest.fixture(autouse=True)
def email_backend(settings):
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    settings.DEFAULT_FROM_EMAIL = "noreply@example.com"


@pytest.fixture
def user():
    return User.objects.create_user(
        email="owner@example.com",
        password="correct-horse-battery",
    )


@pytest.fixture
def reminder(user):
    todo_list = ToDoList.objects.create(user=user, name="Work")
    task = Task.objects.create(todo_list=todo_list, text="Finish report")

    return Reminder.objects.create(
        task=task,
        scheduled_at=timezone.now() - timedelta(minutes=1),
        send_email=True,
        send_push=False,
    )


class TestReminderEmailDelivery:
    def test_successful_delivery(self, reminder):
        result = deliver_reminder_email(reminder.pk)

        reminder.refresh_from_db()

        assert result is True
        assert len(mail.outbox) == 1
        assert mail.outbox[0].to == ["owner@example.com"]
        assert mail.outbox[0].subject == "Task reminder: Finish report"
        assert "Work" in mail.outbox[0].body
        assert reminder.email_status == Reminder.DeliveryStatus.SENT
        assert reminder.email_attempts == 1
        assert reminder.email_sent_at is not None
        assert reminder.email_last_error == ""

    def test_successful_delivery_is_not_repeated(self, reminder):
        assert deliver_reminder_email(reminder.pk) is True
        assert deliver_reminder_email(reminder.pk) is False

        reminder.refresh_from_db()

        assert len(mail.outbox) == 1
        assert reminder.email_attempts == 1

    def test_future_reminder_is_not_sent(self, reminder):
        reminder.scheduled_at = timezone.now() + timedelta(hours=1)
        reminder.save(update_fields=["scheduled_at"])

        assert deliver_reminder_email(reminder.pk) is False

        reminder.refresh_from_db()

        assert reminder.email_attempts == 0
        assert reminder.email_status == Reminder.DeliveryStatus.PENDING
        assert mail.outbox == []

    def test_disabled_email_preference_cancels_channel(self, reminder, user):
        user.email_reminders_enabled = False
        user.save(update_fields=["email_reminders_enabled"])

        assert deliver_reminder_email(reminder.pk) is False

        reminder.refresh_from_db()

        assert reminder.email_status == Reminder.DeliveryStatus.CANCELLED
        assert reminder.email_attempts == 0
        assert mail.outbox == []

    def test_completed_task_cancels_channel(self, reminder):
        reminder.task.is_completed = True
        reminder.task.save(update_fields=["is_completed"])

        assert deliver_reminder_email(reminder.pk) is False

        reminder.refresh_from_db()

        assert reminder.email_status == Reminder.DeliveryStatus.CANCELLED
        assert reminder.email_attempts == 0

    def test_failed_delivery_schedules_first_retry(self, reminder, monkeypatch):
        def fail_sending(**kwargs):
            raise SMTPException("SMTP temporarily unavailable")

        monkeypatch.setattr(
            "apps.tasks.services.reminder_email.send_mail",
            fail_sending,
        )

        assert deliver_reminder_email(reminder.pk) is False

        reminder.refresh_from_db()

        assert reminder.email_status == Reminder.DeliveryStatus.PENDING
        assert reminder.email_attempts == 1
        assert reminder.email_next_attempt_at is not None
        assert reminder.email_last_error == "SMTP temporarily unavailable"
        assert reminder.email_next_attempt_at >= (
            reminder.email_last_attempt_at + RETRY_DELAYS[0]
        )

    def test_four_failed_attempts_mark_delivery_failed(self, reminder, monkeypatch):
        def fail_sending(**kwargs):
            raise SMTPException("SMTP unavailable")

        monkeypatch.setattr(
            "apps.tasks.services.reminder_email.send_mail",
            fail_sending,
        )

        for attempt in range(MAX_ATTEMPTS):
            reminder.refresh_from_db()

            if attempt:
                reminder.email_next_attempt_at = timezone.now() - timedelta(seconds=1)
                reminder.save(update_fields=["email_next_attempt_at"])

            assert deliver_reminder_email(reminder.pk) is False

        reminder.refresh_from_db()

        assert reminder.email_attempts == MAX_ATTEMPTS
        assert reminder.email_status == Reminder.DeliveryStatus.FAILED
        assert reminder.email_next_attempt_at is None
        assert reminder.email_last_error == "SMTP unavailable"
        assert mail.outbox == []

    def test_push_only_reminder_does_not_send_email(self, reminder):
        reminder.send_email = False
        reminder.send_push = True
        reminder.email_status = Reminder.DeliveryStatus.CANCELLED
        reminder.save(update_fields=["send_email", "send_push", "email_status"])

        assert deliver_reminder_email(reminder.pk) is False

        reminder.refresh_from_db()

        assert reminder.email_attempts == 0
        assert reminder.email_status == Reminder.DeliveryStatus.CANCELLED
        assert mail.outbox == []

    def test_active_lease_prevents_duplicate_attempt(self, reminder, monkeypatch):
        def send_once(**kwargs):
            reminder.refresh_from_db()

            assert reminder.email_next_attempt_at > timezone.now()
            assert deliver_reminder_email(reminder.pk) is False

            return 1

        monkeypatch.setattr(
            "apps.tasks.services.reminder_email.send_mail",
            send_once,
        )

        assert deliver_reminder_email(reminder.pk) is True

        reminder.refresh_from_db()

        assert reminder.email_attempts == 1
        assert reminder.email_status == Reminder.DeliveryStatus.SENT

    def test_expired_lease_allows_recovery(self, reminder):
        reminder.email_attempts = 1
        reminder.email_last_attempt_at = timezone.now() - timedelta(minutes=11)
        reminder.email_next_attempt_at = timezone.now() - timedelta(minutes=1)
        reminder.save(
            update_fields=[
                "email_attempts",
                "email_last_attempt_at",
                "email_next_attempt_at",
            ]
        )

        assert deliver_reminder_email(reminder.pk) is True

        reminder.refresh_from_db()

        assert reminder.email_attempts == 2
        assert reminder.email_status == Reminder.DeliveryStatus.SENT
