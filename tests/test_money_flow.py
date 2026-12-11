import json
import uuid

from django.contrib.auth.models import User
from django.test import TestCase

from apps.notifications.models import Notification
from apps.transactions.models import Transaction
from apps.wallets.models import Account


class MoneyFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('alex@example.com', 'alex@example.com', 'pw', first_name='Alex')
        self.client.force_login(self.user)
        self.bank = Account.objects.create(user=self.user, name='BPI', kind='bank', opening_balance=1000)

    def deposit(self, **data):
        base = {'kind': 'income', 'amount': '500', 'description': 'Salary', 'category': 'salary',
                'account': self.bank.pk, 'date': '2026-12-01', 'note': ''}
        return self.client.post('/add/', {**base, **data})

    def test_new_account_is_recorded_once_without_doubling_balance(self):
        opened = Transaction.all_objects.get(kind='opening', account=self.bank)
        self.assertEqual((opened.amount, opened.source, opened.destination), (1000, 'Starting balance', 'BPI'))
        self.assertEqual(self.bank.balance, 1000)
        self.bank.opening_balance = 1200
        self.bank.save()
        opened.refresh_from_db()
        self.assertEqual((opened.amount, self.bank.balance), (1200, 1200))

    def test_pending_deposit_changes_nothing_until_received(self):
        self.deposit(pending='on')
        tx = Transaction.all_objects.get(kind='income')
        self.assertEqual((tx.status, self.bank.balance), ('pending', 1000))
        self.assertFalse(Notification.objects.filter(event_key=f'deposit-{tx.pk}').exists())

        for _ in range(2):  # second tap is a no-op
            self.client.post(f'/activity/{tx.pk}/status/', {'status': 'confirmed'})
        self.assertEqual(self.bank.balance, 1500)
        note = Notification.objects.get(event_key=f'deposit-{tx.pk}')
        self.assertIn('₱500.00', note.message)
        self.assertIn('₱1,500.00', note.message)

    def test_failed_deposit_never_counts_or_notifies(self):
        self.deposit(pending='on')
        tx = Transaction.all_objects.get(kind='income')
        self.client.post(f'/activity/{tx.pk}/status/', {'status': 'failed'})
        self.client.post(f'/activity/{tx.pk}/status/', {'status': 'confirmed'})  # can't flip a failed one
        tx.refresh_from_db()
        self.assertEqual((tx.status, self.bank.balance), ('failed', 1000))
        self.assertFalse(Notification.objects.filter(event_key=f'deposit-{tx.pk}').exists())

    def test_confirmed_deposit_notifies_right_away(self):
        self.deposit()
        tx = Transaction.objects.get(kind='income')
        self.assertTrue(Notification.objects.filter(event_key=f'deposit-{tx.pk}').exists())

    def test_same_form_submitted_twice_saves_once(self):
        rid = str(uuid.uuid4())
        self.deposit(request_id=rid)
        self.deposit(request_id=rid)
        self.assertEqual(Transaction.objects.filter(kind='income').count(), 1)
        self.assertEqual(self.bank.balance, 1500)

    def test_history_shows_pending_and_opening_entries(self):
        self.deposit(pending='on')
        items = [t for d in self.client.get('/activity/').context['days'] for t in d['items']]
        self.assertEqual(sorted(t.kind for t in items), ['income', 'opening'])

    def test_backup_includes_pending_entries(self):
        self.user.is_superuser = True
        self.user.save()
        self.deposit(pending='on')
        data = json.loads(b''.join(self.client.get('/backup/download/')))
        statuses = [r['fields']['status'] for r in data if r['model'] == 'transactions.transaction']
        self.assertIn('pending', statuses)

    def test_backup_restores_without_duplicate_entries(self):
        from io import StringIO
        from django.core.management import call_command
        self.deposit(pending='on')
        out = StringIO()
        call_command('dumpdata', 'auth.user', 'wallets', 'transactions', all=True, stdout=out)
        before = Transaction.all_objects.count()
        Account.objects.all().delete(); Transaction.all_objects.all().delete()
        path = __import__('tempfile').mktemp(suffix='.json')
        open(path, 'w', encoding='utf-8').write(out.getvalue())
        call_command('loaddata', path, verbosity=0)
        self.assertEqual(Transaction.all_objects.count(), before)
