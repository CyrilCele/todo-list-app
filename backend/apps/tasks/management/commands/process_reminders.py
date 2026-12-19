"""Process due email and Web Push task reminders."""

from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from apps.tasks.models import Reminder
from apps.tasks.services.reminder_email import deliver_reminder_email
from apps.tasks.services.reminder_push import deliver_reminder_push


class Command(BaseCommand):
    help = "Process due task reminder emails and push notifications."

    def add_arguments(self, parser):
        parser.add_argument(
            "--limit",
            type=int,
            default=500,
            help="Maximum number of reminders to process per run.",
        )

    def handle(self, *args, **options):
        limit = options["limit"]

        if limit < 1:
            self.stderr.write(self.style.ERROR("--limit must be greater than 0."))
            return

        now = timezone.now()

        email_due = (
            Q(send_email=True)
            & Q(email_status=Reminder.DeliveryStatus.PENDING)
            & (
                Q(email_next_attempt_at__isnull=True)
                | Q(email_next_attempt_at__lte=now)
            )
        )
        push_due = (
            Q(send_push=True)
            & Q(push_status=Reminder.DeliveryStatus.PENDING)
            & (Q(push_next_attempt_at__isnull=True) | Q(push_next_attempt_at__lte=now))
        )

        reminder_ids = list(
            Reminder.objects.filter(scheduled_at__lte=now)
            .filter(email_due | push_due)
            .order_by("scheduled_at", "pk")
            .values_list("pk", flat=True)[:limit]
        )

        email_sent = 0
        push_sent = 0
        not_sent = 0

        for reminder_id in reminder_ids:
            try:
                reminder = Reminder.objects.get(pk=reminder_id)
            except Reminder.DoesNotExist:
                not_sent += 1
                self.stderr.write(
                    self.style.WARNING(
                        f"Reminder {reminder_id} no longer exists; skipped."
                    )
                )
                continue

            if (
                reminder.send_email
                and reminder.email_status == Reminder.DeliveryStatus.PENDING
                and (
                    reminder.email_next_attempt_at is None
                    or reminder.email_next_attempt_at <= now
                )
            ):
                try:
                    if deliver_reminder_email(reminder_id):
                        email_sent += 1
                    else:
                        not_sent += 1
                except Reminder.DoesNotExist:
                    not_sent += 1
                    self.stderr.write(
                        self.style.WARNING(
                            f"Reminder {reminder_id} no longer exists "
                            "during email delivery."
                        )
                    )

            if (
                reminder.send_push
                and reminder.push_status == Reminder.DeliveryStatus.PENDING
                and (
                    reminder.push_next_attempt_at is None
                    or reminder.push_next_attempt_at <= now
                )
            ):
                try:
                    if deliver_reminder_push(reminder_id):
                        push_sent += 1
                    else:
                        not_sent += 1
                except Reminder.DoesNotExist:
                    not_sent += 1
                    self.stderr.write(
                        self.style.WARNING(
                            f"Reminder {reminder_id} no longer exists "
                            "during push delivery."
                        )
                    )

        total_sent = email_sent + push_sent

        self.stdout.write(
            self.style.SUCCESS(
                f"Reminder run complete: "
                f"{len(reminder_ids)} processed, "
                f"{total_sent} sent "
                f"({email_sent} email, {push_sent} push), "
                f"{not_sent} not sent."
            )
        )
