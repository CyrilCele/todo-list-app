"""Email delivery for scheduled task reminders."""

from datetime import timedelta
from smtplib import SMTPException

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from apps.tasks.models import Reminder

MAX_ATTEMPTS = 4
ATTEMPT_LEASE = timedelta(minutes=10)
RETRY_DELAYS = (
    timedelta(minutes=5),
    timedelta(minutes=15),
    timedelta(minutes=60),
)


def _claim_email_attempt(reminder_id, now):
    """Atomically claim one eligible email attempt."""
    with transaction.atomic():
        reminder = Reminder.objects.select_related(
            "task",
            "task__todo_list",
            "task__todo_list__user",
        ).get(pk=reminder_id)

        user = reminder.task.todo_list.user

        if reminder.email_status != Reminder.DeliveryStatus.PENDING:
            return None

        if reminder.task.is_completed:
            Reminder.objects.filter(pk=reminder_id).update(
                email_status=Reminder.DeliveryStatus.CANCELLED,
                email_next_attempt_at=None,
            )
            return None

        if not reminder.send_email:
            return None

        if not user.email_reminders_enabled:
            Reminder.objects.filter(pk=reminder_id).update(
                email_status=Reminder.DeliveryStatus.CANCELLED,
                email_next_attempt_at=None,
            )
            return None

        if reminder.scheduled_at > now:
            return None

        if (
            reminder.email_next_attempt_at is not None
            and reminder.email_next_attempt_at > now
        ):
            return None

        if reminder.email_attempts >= MAX_ATTEMPTS:
            Reminder.objects.filter(pk=reminder_id).update(
                email_status=Reminder.DeliveryStatus.FAILED,
                email_next_attempt_at=None,
            )
            return None

        claimed = (
            Reminder.objects.filter(
                pk=reminder_id,
                email_status=Reminder.DeliveryStatus.PENDING,
                email_attempts=reminder.email_attempts,
            )
            .filter(
                Q(email_next_attempt_at__isnull=True)
                | Q(email_next_attempt_at__lte=now)
            )
            .update(
                email_attempts=F("email_attempts") + 1,
                email_last_attempt_at=now,
                email_next_attempt_at=now + ATTEMPT_LEASE,
            )
        )

        if not claimed:
            return None

        reminder.refresh_from_db()
        return reminder


def _record_email_success(reminder_id, sent_at):
    """Record successful delivery."""
    Reminder.objects.filter(
        pk=reminder_id,
        email_status=Reminder.DeliveryStatus.PENDING,
    ).update(
        email_status=Reminder.DeliveryStatus.SENT,
        email_sent_at=sent_at,
        email_next_attempt_at=None,
        email_last_error="",
    )


def _record_email_failure(reminder_id, attempts, error, failed_at):
    """Schedule another attempt or mark delivery as permanently failed."""
    if attempts >= MAX_ATTEMPTS:
        status = Reminder.DeliveryStatus.FAILED
        next_attempt = None
    else:
        status = Reminder.DeliveryStatus.PENDING
        next_attempt = failed_at + RETRY_DELAYS[attempts - 1]

    Reminder.objects.filter(
        pk=reminder_id,
        email_status=Reminder.DeliveryStatus.PENDING,
    ).update(
        email_status=status,
        email_next_attempt_at=next_attempt,
        email_last_error=str(error)[:2000],
    )


def deliver_reminder_email(reminder_id):
    """Attempt email delivery for one reminder.

    Returns True when the email is accepted by Django's configured email
    backend, False when no attempt is made or delivery fails.
    """
    now = timezone.now()
    reminder = _claim_email_attempt(reminder_id, now)

    if reminder is None:
        return False

    task = reminder.task
    user = task.todo_list.user

    subject = f"Task reminder: {task.text}"
    message = (
        f"Hello,\n\n"
        f"This is a reminder about your task:\n\n"
        f"{task.text}\n\n"
        f"List: {task.todo_list.name}\n\n"
        f"Open To-Do List App to view your task.\n"
    )

    try:
        sent_count = send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )

        if sent_count != 1:
            raise RuntimeError("The email backend did not accept the message.")

    except (OSError, SMTPException, RuntimeError) as error:
        _record_email_failure(
            reminder.pk,
            reminder.email_attempts,
            error,
            timezone.now(),
        )
        return False

    _record_email_success(reminder.pk, timezone.now())
    return True
