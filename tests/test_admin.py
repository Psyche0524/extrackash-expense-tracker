from django.contrib.auth.models import User
from django.test import TestCase

from apps.transactions.models import Transaction
from apps.wallets.models import Account

ADMIN_PAGES = ['/admin-panel/', '/admin-panel/users/', '/admin-panel/transactions/', '/backup/download/']


class AdminDashboardTests(TestCase):
    def setUp(self):
        self.boss = User.objects.create_superuser('boss@example.com', 'boss@example.com', 'pw', first_name='Boss')
        self.alex = User.objects.create_user('alex@example.com', 'alex@example.com', 'pw', first_name='Alex')
        bank = Account.objects.create(user=self.alex, name='BPI')
        Transaction.objects.create(user=self.alex, account=bank, amount=150, description='Lunch')

    def test_normal_users_and_visitors_cannot_see_admin_pages(self):
        for url in ADMIN_PAGES + [f'/admin-panel/users/{self.alex.pk}/']:
            with self.subTest(url=url, who='visitor'):
                self.assertNotEqual(self.client.get(url).status_code, 200)
        self.client.force_login(self.alex)
        for url in ADMIN_PAGES + [f'/admin-panel/users/{self.boss.pk}/']:
            with self.subTest(url=url, who='normal user'):
                self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(f'/admin-panel/users/{self.boss.pk}/delete/').status_code, 404)
        self.assertTrue(User.objects.filter(pk=self.boss.pk).exists())
        self.assertNotContains(self.client.get('/settings/'), 'Admin panel')

    def test_superuser_sees_dashboard_users_and_records(self):
        self.client.force_login(self.boss)
        self.assertContains(self.client.get('/settings/'), 'Admin panel')
        dash = self.client.get('/admin-panel/')
        self.assertEqual((dash.context['users'], dash.context['transactions']), (2, 1))
        self.assertContains(self.client.get('/admin-panel/users/?q=alex'), 'alex@example.com')
        self.assertNotContains(self.client.get('/admin-panel/users/?q=alex'), 'boss@example.com')
        self.assertContains(self.client.get('/admin-panel/users/?show=superusers'), 'boss@example.com')
        detail = self.client.get(f'/admin-panel/users/{self.alex.pk}/')
        self.assertContains(detail, 'Lunch')
        backup = self.client.get('/backup/download/')
        self.assertEqual(backup['Content-Type'], 'application/json')

    def test_deactivate_and_delete_another_user(self):
        self.client.force_login(self.boss)
        self.client.post(f'/admin-panel/users/{self.alex.pk}/toggle/')
        self.alex.refresh_from_db()
        self.assertFalse(self.alex.is_active)
        self.assertContains(self.client.get('/admin-panel/users/?show=inactive'), 'alex@example.com')
        self.client.post(f'/admin-panel/users/{self.alex.pk}/delete/')
        self.assertFalse(User.objects.filter(pk=self.alex.pk).exists())
        self.assertFalse(Transaction.objects.exists())  # their records go with them

    def test_superuser_cannot_lock_themselves_out(self):
        self.client.force_login(self.boss)
        self.client.post(f'/admin-panel/users/{self.boss.pk}/toggle/')
        self.client.post(f'/admin-panel/users/{self.boss.pk}/delete/')
        self.boss.refresh_from_db()
        self.assertTrue(self.boss.is_active)

    def test_actions_need_post(self):
        self.client.force_login(self.boss)
        self.assertEqual(self.client.get(f'/admin-panel/users/{self.alex.pk}/delete/').status_code, 405)
        self.assertTrue(User.objects.filter(pk=self.alex.pk).exists())

    def test_admin_panel_has_its_own_login_for_superusers_only(self):
        self.assertRedirects(self.client.get('/admin-panel/'), '/admin-panel/login/?next=/admin-panel/')
        normal = self.client.post('/admin-panel/login/', {'username': 'alex@example.com', 'password': 'pw'})
        self.assertContains(normal, 'This login is for admins only.')
        self.assertFalse(normal.wsgi_request.user.is_authenticated)
        boss = self.client.post('/admin-panel/login/', {'username': 'boss@example.com', 'password': 'pw'})
        self.assertRedirects(boss, '/admin-panel/')

    def test_dashboard_totals_count_confirmed_money_only(self):
        bank = Account.objects.get(user=self.alex)
        Transaction.objects.create(user=self.alex, account=bank, kind='income', amount=500, description='Salary')
        Transaction.objects.create(user=self.alex, account=bank, kind='income', amount=900, description='Bonus',
                                   status='pending')
        self.client.force_login(self.boss)
        dash = self.client.get('/admin-panel/').context
        self.assertEqual((dash['deposited'], dash['pending']), (500, 1))
        self.assertContains(self.client.get('/admin-panel/transactions/?status=pending'), 'Bonus')

    def test_admin_confirms_pending_deposit_and_user_is_notified(self):
        from apps.notifications.models import Notification
        bank = Account.objects.get(user=self.alex)
        tx = Transaction.objects.create(user=self.alex, account=bank, kind='income', amount=900,
                                        description='Bonus', status='pending')
        self.client.force_login(self.boss)
        for _ in range(2):
            self.client.post(f'/admin-panel/transactions/{tx.pk}/status/', {'status': 'confirmed'})
        self.assertEqual(bank.balance, 750)  # 900 in, minus the 150 lunch from setUp
        self.assertEqual(Notification.objects.filter(user=self.alex, event_key=f'deposit-{tx.pk}').count(), 1)
