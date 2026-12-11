from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import User
from django.test import TestCase

from apps.transactions.models import Transaction
from apps.wallets.models import Account


class DataEditorTests(TestCase):
    def setUp(self):
        self.boss = User.objects.create_superuser('boss', 'boss@example.com', 'pw')
        self.alex = User.objects.create_user('alex@example.com', 'alex@example.com', 'pw', first_name='Alex')
        self.bank = Account.objects.create(user=self.alex, name='BPI', opening_balance=1000)
        self.client.force_login(self.boss)

    def test_only_superusers_get_in(self):
        self.client.force_login(self.alex)
        for url in ('/admin-panel/data/', '/admin-panel/data/wallets/account/',
                    f'/admin-panel/data/wallets/account/{self.bank.pk}/'):
            self.assertEqual(self.client.get(url).status_code, 404)
        self.client.post(f'/admin-panel/data/wallets/account/{self.bank.pk}/delete/')
        self.assertTrue(Account.objects.filter(pk=self.bank.pk).exists())

    def test_index_lists_every_registered_table(self):
        page = self.client.get('/admin-panel/data/')
        for name in ('Accounts', 'Transactions', 'Users', 'Debts', 'Notifications'):
            self.assertContains(page, name)
        self.assertEqual(self.client.get('/admin-panel/data/nope/thing/').status_code, 404)

    def test_list_shows_hidden_entries_and_searches(self):
        Transaction.objects.create(user=self.alex, account=self.bank, kind='income', amount=5, description='Bonus',
                                   status='pending')
        Transaction.objects.create(user=self.alex, account=self.bank, amount=5, description='Lunch')
        page = self.client.get('/admin-panel/data/transactions/transaction/?q=bonus')
        self.assertContains(page, 'Bonus')
        self.assertNotContains(page, 'Lunch')
        self.assertContains(self.client.get('/admin-panel/data/transactions/transaction/'), 'BPI opened')

    def test_add_edit_delete_are_logged(self):
        self.client.post('/admin-panel/data/wallets/account/add/', {
            'user': self.alex.pk, 'name': 'GCash', 'kind': 'wallet', 'opening_balance': '50', 'provider': 'gcash'})
        gcash = Account.objects.get(name='GCash')
        self.client.post(f'/admin-panel/data/wallets/account/{gcash.pk}/', {
            'user': self.alex.pk, 'name': 'GCash', 'kind': 'wallet', 'opening_balance': '75', 'provider': 'gcash'})
        gcash.refresh_from_db()
        self.assertEqual(gcash.opening_balance, 75)
        self.client.post(f'/admin-panel/data/wallets/account/{gcash.pk}/delete/')
        self.assertFalse(Account.objects.filter(name='GCash').exists())
        flags = list(LogEntry.objects.filter(object_repr__icontains='GCash').order_by('id').values_list('action_flag', flat=True))
        self.assertEqual(flags, [1, 2, 3])  # added, changed, deleted

    def test_users_add_password_and_no_self_lockout(self):
        self.client.post('/admin-panel/data/auth/user/add/', {
            'username': 'jonas', 'password1': 'a-long-pass-123', 'password2': 'a-long-pass-123'})
        jonas = User.objects.get(username='jonas')
        self.client.post(f'/admin-panel/data/users/{jonas.pk}/password/', {
            'new_password1': 'another-pass-456', 'new_password2': 'another-pass-456'})
        jonas.refresh_from_db()
        self.assertTrue(jonas.check_password('another-pass-456'))

        me = f'/admin-panel/data/auth/user/{self.boss.pk}/'
        page = self.client.post(me, {'username': 'boss', 'is_active': 'on', 'is_staff': 'on'})  # superuser unticked
        self.assertContains(page, "You can&#x27;t remove your own admin access")
        self.client.post(f'{me}delete/')
        self.boss.refresh_from_db()
        self.assertTrue(self.boss.is_superuser)

    def test_manage_pages_link_to_add_and_edit(self):
        tx = Transaction.objects.create(user=self.alex, account=self.bank, amount=5, description='Lunch')
        self.assertContains(self.client.get('/admin-panel/users/'), '/admin-panel/data/auth/user/add/')
        self.assertContains(self.client.get(f'/admin-panel/users/{self.alex.pk}/'), f'/admin-panel/data/auth/user/{self.alex.pk}/')
        page = self.client.get('/admin-panel/transactions/')
        self.assertContains(page, '/admin-panel/data/transactions/transaction/add/')
        self.assertContains(page, f'/admin-panel/data/transactions/transaction/{tx.pk}/')
        self.assertEqual(self.client.get(f'/admin-panel/data/transactions/transaction/{tx.pk}/').status_code, 200)
