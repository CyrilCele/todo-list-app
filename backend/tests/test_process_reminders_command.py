"""Tests for the scheduled reminder management command."""

from datetime import timedelta
from io import StringIO

import pytest
from apps.tasks.models import Reminder, Task
from apps.todo_lists.models import ToDoList
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.utils import timezone

pytestmark = pytest.mark.django_db

User = get_user_model()


@pytest.fixture
def user():
    return User.objects.create_user(
        email="command-owner@example.com",
        password="correct-horse-battery",
    )


@pytest.fixture
def make_reminder(user):
    todo_list = ToDoList.objects.create(user=user, name="Work")

    def create(
        text,
        scheduled_at=None,
        send_email=True,
        send_push=False,
    ):
        task = Task.objects.create(todo_list=todo_list, text=text)
        return Reminder.objects.create(
            task=task,
            scheduled_at=scheduled_at or timezone.now() - timedelta(minutes=1),
            send_email=send_email,
            send_push=send_push,
        )

    return create


class TestProcessRemindersCommand:
    def test_processes_due_email_reminders(self, make_reminder, monkeypatch):
        reminder = make_reminder("Finish report")
        processed = []

        def deliver(reminder_id):
            processed.append(reminder_id)
            return True

        monkeypatch.setattr(
            "apps.tasks.management.commands.process_reminders.deliver_reminder_email",
            deliver,
        )

        output = StringIO()
        call_command("process_reminders", stdout=output)

        assert processed == [reminder.pk]
        assert "1 processed" in output.getvalue()
        assert "1 sent" in output.getvalue()

    def test_excludes_future_reminders(self, make_reminder, monkeypatch):
        make_reminder(
            "Future task",
            scheduled_at=timezone.now() + timedelta(hours=1),
        )
        processed = []

        monkeypatch.setattr(
            "apps.tasks.management.commands.process_reminders.deliver_reminder_email",
            lambda reminder_id: processed.append(reminder_id) or True,
        )

        call_command("process_reminders", stdout=StringIO())

        assert processed == []

    def test_processes_push_only_reminders(self, make_reminder, monkeypatch):
        reminder = make_reminder(
            "Push task",
            send_email=False,
            send_push=True,
        )
        processed = []

        monkeypatch.setattr(
            "apps.tasks.management.commands.process_reminders.deliver_reminder_push",
            lambda reminder_id: processed.append(reminder_id) or True,
        )

        output = StringIO()
        call_command("process_reminders", stdout=output)

        assert processed == [reminder.pk]
        assert "1 push" in output.getvalue()

    def test_processes_both_channels_independently(self, make_reminder, monkeypatch):
        reminder = make_reminder(
            "Both channels",
            send_email=True,
            send_push=True,
        )
        email_processed = []
        push_processed = []

        monkeypatch.setattr(
            "apps.tasks.management.commands.process_reminders.deliver_reminder_email",
            lambda reminder_id: email_processed.append(reminder_id) or True,
        )
        monkeypatch.setattr(
            "apps.tasks.management.commands.process_reminders.deliver_reminder_push",
            lambda reminder_id: push_processed.append(reminder_id) or True,
        )

        output = StringIO()
        call_command("process_reminders", stdout=output)

        assert email_processed == [reminder.pk]
        assert push_processed == [reminder.pk]
        assert "2 sent" in output.getvalue()
        assert "1 email, 1 push" in output.getvalue()

    def test_respects_processing_limit(self, make_reminder, monkeypatch):
        first = make_reminder(
            "First task",
            scheduled_at=timezone.now() - timedelta(minutes=3),
        )
        second = make_reminder(
            "Second task",
            scheduled_at=timezone.now() - timedelta(minutes=2),
        )
        make_reminder(
            "Third task",
            scheduled_at=timezone.now() - timedelta(minutes=1),
        )
        processed = []

        monkeypatch.setattr(
            "apps.tasks.management.commands.process_reminders.deliver_reminder_email",
            lambda reminder_id: processed.append(reminder_id) or True,
        )

        call_command("process_reminders", "--limit=2", stdout=StringIO())

        assert processed == [first.pk, second.pk]

    def test_rejects_non_positive_limit(self):
        output = StringIO()
        errors = StringIO()

        call_command(
            "process_reminders",
            "--limit=0",
            stdout=output,
            stderr=errors,
        )

        assert "--limit must be greater than 0." in errors.getvalue()

    def test_unexpected_errors_are_not_silenced(self, make_reminder, monkeypatch):
        make_reminder("Failing task")

        def raise_error(reminder_id):
            raise ValueError("Unexpected programming error")

        monkeypatch.setattr(
            "apps.tasks.management.commands.process_reminders.deliver_reminder_email",
            raise_error,
        )

        with pytest.raises(ValueError, match="Unexpected programming error"):
            call_command("process_reminders", stdout=StringIO())
