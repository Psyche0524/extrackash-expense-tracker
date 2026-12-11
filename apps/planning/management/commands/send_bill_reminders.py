
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.notifications.services import create_user_notification
from apps.planning.models import PlannedPayment


class Command(BaseCommand):
    help = 'Send upcoming and overdue bill reminders.'

    def handle(self, *args, **options):
        today = timezone.localdate()
        upcoming_date = today + timedelta(days=3)

        payments = PlannedPayment.objects.filter(
            active=True,
            kind='expense',
        ).select_related('user')

        upcoming_count = 0
        overdue_count = 0

        for payment in payments:
            due_date = payment.next_date

            if due_date == upcoming_date:
                create_user_notification(
                    user=payment.user,
                    title='Upcoming Bill',
                    message=(
                        f'{payment.name} is due in 3 days. '
                        f'Amount: ₱{payment.amount:,.2f}.'
                    ),
                    notification_type='bill_due',
                    event_key=f'bill-upcoming-{payment.pk}-{due_date}',
                    link='/plan/planned/',
                    email=True,
                )
                upcoming_count += 1

            elif due_date < today:
                create_user_notification(
                    user=payment.user,
                    title='Overdue Bill',
                    message=(
                        f'{payment.name} is overdue (was due {due_date:%b} {due_date.day}). '
                        f'Amount: ₱{payment.amount:,.2f}.'
                    ),
                    notification_type='bill_overdue',
                    event_key=f'bill-overdue-{payment.pk}-{due_date}',
                    link='/plan/planned/',
                    email=True,
                )
                overdue_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Bill reminders checked. '
                f'Upcoming: {upcoming_count}, Overdue: {overdue_count}'
            )
        )
