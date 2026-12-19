"""Web Push delivery for scheduled task reminders."""

import json
from datetime import timedelta
from email.utils import parsedate_to_datetime

from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from pywebpush import WebPushException, webpush
from requests.exceptions import RequestException

from apps.accounts.models import PushSubscription
from apps.accounts.services.vapid import (
    get_vapid_private_key,
    get_vapid_subject,
)
from apps.tasks.models import Reminder

MAX_ATTEMPTS = 4
ATTEMPT_LEASE = timedelta(minutes=10)
RETRY_DELAYS = (
    timedelta(minutes=5),
    timedelta(minutes=15),
    timedelta(minutes=60),
)


def _claim_push_attempt(reminder_id, now):
    """Atomically claim one eligible push attempt."""
    with transaction.atomic():
        reminder = Reminder.objects.select_related(
            "task",
            "task__todo_list",
            "task__todo_list__user",
        ).get(pk=reminder_id)

        user = reminder.task.todo_list.user

        if reminder.push_status != Reminder.DeliveryStatus.PENDING:
            return None

        if reminder.task.is_completed:
            Reminder.objects.filter(pk=reminder_id).update(
                push_status=Reminder.DeliveryStatus.CANCELLED,
                push_next_attempt_at=None,
            )
            return None

        if not reminder.send_push:
            return None

        if not user.push_notifications_enabled:
            Reminder.objects.filter(pk=reminder_id).update(
                push_status=Reminder.DeliveryStatus.CANCELLED,
                push_next_attempt_at=None,
            )
            return None

        if reminder.scheduled_at > now:
            return None

        if (
            reminder.push_next_attempt_at is not None
            and reminder.push_next_attempt_at > now
        ):
            return None

        if reminder.push_attempts >= MAX_ATTEMPTS:
            Reminder.objects.filter(pk=reminder_id).update(
                push_status=Reminder.DeliveryStatus.FAILED,
                push_next_attempt_at=None,
            )
            return None

        claimed = (
            Reminder.objects.filter(
                pk=reminder_id,
                push_status=Reminder.DeliveryStatus.PENDING,
                push_attempts=reminder.push_attempts,
            )
            .filter(
                Q(push_next_attempt_at__isnull=True) | Q(push_next_attempt_at__lte=now)
            )
            .update(
                push_attempts=F("push_attempts") + 1,
                push_last_attempt_at=now,
                push_next_attempt_at=now + ATTEMPT_LEASE,
            )
        )

        if not claimed:
            return None

        reminder.refresh_from_db()
        return reminder


def _parse_retry_after(value, now):
    """Parse Retry-After as seconds or an HTTP date."""
    if not value:
        return None

    try:
        seconds = int(value)
    except (TypeError, ValueError):
        try:
            retry_at = parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return None

        if retry_at is None:
            return None

        if timezone.is_naive(retry_at):
            retry_at = timezone.make_aware(retry_at, timezone=now.tzinfo)

        return max(retry_at, now)

    if seconds < 0:
        return None

    return now + timedelta(seconds=seconds)


def _record_push_success(reminder_id, sent_at):
    """Record successful push delivery."""
    Reminder.objects.filter(
        pk=reminder_id,
        push_status=Reminder.DeliveryStatus.PENDING,
    ).update(
        push_status=Reminder.DeliveryStatus.SENT,
        push_sent_at=sent_at,
        push_next_attempt_at=None,
        push_last_error="",
    )


def _record_push_failure(
    reminder_id, attempts, error, failed_at, *, retry_at=None, permanent=False
):
    """Schedule another attempt or mark delivery as permanently failed."""
    if permanent or attempts >= MAX_ATTEMPTS:
        status = Reminder.DeliveryStatus.FAILED
        next_attempt = None
    else:
        status = Reminder.DeliveryStatus.PENDING
        next_attempt = retry_at or (failed_at + RETRY_DELAYS[attempts - 1])

    Reminder.objects.filter(
        pk=reminder_id,
        push_status=Reminder.DeliveryStatus.PENDING,
    ).update(
        push_status=status,
        push_next_attempt_at=next_attempt,
        push_last_error=str(error)[:2000],
    )


def _record_push_cancelled(reminder_id, reason):
    """Cancel delivery when no usable browser subscriptions remain."""
    Reminder.objects.filter(
        pk=reminder_id,
        push_status=Reminder.DeliveryStatus.PENDING,
    ).update(
        push_status=Reminder.DeliveryStatus.CANCELLED,
        push_next_attempt_at=None,
        push_last_error=str(reason)[:2000],
    )


def deliver_reminder_push(reminder_id):
    """Attempt push delivery to all active subscriptions for a reminder.

    Returns True if at least one subscription accepts the notification.
    Expired subscriptions are deleted. Transient failures are retried.
    """
    now = timezone.now()
    reminder = _claim_push_attempt(reminder_id, now)

    if reminder is None:
        return False

    user = reminder.task.todo_list.user
    subscriptions = list(PushSubscription.objects.filter(user=user).order_by("pk"))

    if not subscriptions:
        _record_push_cancelled(
            reminder.pk,
            "No active push subscriptions are registered.",
        )
        return False

    try:
        vapid_private_key = get_vapid_private_key()
        vapid_subject = get_vapid_subject()
    except ImproperlyConfigured as error:
        _record_push_failure(
            reminder.pk,
            reminder.push_attempts,
            error,
            timezone.now(),
        )
        return False

    task = reminder.task
    payload = json.dumps(
        {
            "title": "Task reminder",
            "body": task.text,
            "url": "/dashboard/",
            "tag": f"task-reminder-{task.pk}",
            "task_id": task.pk,
            "list_name": task.todo_list.name,
        }
    )

    delivered = False
    transient_errors = []
    permanent_errors = []
    retry_times = []
    expired_count = 0

    for subscription in subscriptions:
        subscription_info = {
            "endpoint": subscription.endpoint,
            "keys": {
                "p256dh": subscription.p256dh,
                "auth": subscription.auth,
            },
        }

        try:
            webpush(
                subscription_info=subscription_info,
                data=payload,
                vapid_private_key=vapid_private_key,
                vapid_claims={"sub": vapid_subject},
                ttl=3600,
            )
            delivered = True

        except WebPushException as error:
            response_status = error.status_code

            if response_status in (404, 410):
                subscription.delete()
                expired_count += 1
            elif response_status == 429 or (
                response_status is not None and 500 <= response_status <= 599
            ):
                transient_errors.append(str(error))
                retry_at = _parse_retry_after(error.retry_after, timezone.now())
                if retry_at is not None:
                    retry_times.append(retry_at)
            elif response_status is not None and 400 <= response_status <= 499:
                permanent_errors.append(str(error))
            else:
                transient_errors.append(str(error))

        except (OSError, RequestException, RuntimeError) as error:
            transient_errors.append(str(error))

    if delivered:
        _record_push_success(reminder.pk, timezone.now())
        return True

    if transient_errors:
        error_summary = "; ".join(transient_errors)
        _record_push_failure(
            reminder.pk,
            reminder.push_attempts,
            error_summary,
            timezone.now(),
            retry_at=max(retry_times) if retry_times else None,
        )
        return False

    if permanent_errors:
        _record_push_failure(
            reminder.pk,
            reminder.push_attempts,
            "; ".join(permanent_errors),
            timezone.now(),
            permanent=True,
        )
        return False

    reason = (
        f"No active subscriptions remain; removed {expired_count} "
        "expired subscription(s)."
    )
    _record_push_cancelled(reminder.pk, reason)
    return False
