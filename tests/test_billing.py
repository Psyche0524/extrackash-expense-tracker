from datetime import timedelta
from io import StringIO

from django.contrib.auth.models import User
from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from apps.notifications.models import Notification
from apps.planning.models import PlannedPayment
from apps.transactions.models import Transaction
from apps.wallets.models import Account


class BillingNotificationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('alex@example.com', 'alex@example.com', 'pw', first_name='Alex')
        self.client.force_login(self.user)
        self.bank = Account.objects.create(user=self.user, name='BPI', opening_balance=5000)
        self.today = timezone.localdate()

    def types(self):
        return list(Notification.objects.order_by('id').values_list('notification_type', flat=True))

    def test_new_and_updated_bill_notify_by_bell_and_email(self):
        data = {'kind': 'expense', 'name': 'Meralco', 'amount': '2400', 'category': 'bills',
                'account': self.bank.pk, 'next_date': self.today.isoformat(), 'repeat': 'monthly'}
        self.client.post('/plan/planned/new/', data)
        bill = PlannedPayment.objects.get()
        self.client.post(f'/plan/planned/{bill.pk}/edit/', {**data, 'amount': '2600'})
        self.assertEqual(self.types(), ['bill_new', 'bill_update'])
        self.assertEqual([m.subject for m in mail.outbox], ['Extrackash: New bill', 'Extrackash: Bill updated'])
        self.assertIn('₱2,600.00', mail.outbox[1].body)

    def test_mark_paid_twice_records_one_payment(self):
        bill = PlannedPayment.objects.create(user=self.user, name='Rent', amount=8000, account=self.bank,
                                             next_date=self.today)
        for _ in range(2):  # double tap from the same page
            self.client.post(f'/plan/planned/{bill.pk}/done/', {'due': self.today.isoformat()})
        self.assertEqual(Transaction.objects.filter(description='Rent').count(), 1)
        self.assertEqual(self.types(), ['bill_paid'])
        self.assertEqual(len(mail.outbox), 1)

    def test_reminders_for_due_soon_and_overdue_bills_send_once(self):
        PlannedPayment.objects.create(user=self.user, name='Internet', amount=1500, category='utilities',
                                      next_date=self.today + timedelta(days=3))
        PlannedPayment.objects.create(user=self.user, name='Water', amount=400, next_date=self.today - timedelta(days=2))
        call_command('send_bill_reminders', stdout=StringIO())
        call_command('send_bill_reminders', stdout=StringIO())
        self.assertEqual(sorted(self.types()), ['bill_due', 'bill_overdue'])
        self.assertEqual(len(mail.outbox), 2)
