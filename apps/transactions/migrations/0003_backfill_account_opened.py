from django.db import migrations


def backfill(apps, schema_editor):
    """Give accounts made before this change their 'Account opened' entry."""
    Account = apps.get_model('wallets', 'Account')
    Transaction = apps.get_model('transactions', 'Transaction')
    has_one = set(Transaction.objects.filter(kind='opening').values_list('account_id', flat=True))
    Transaction.objects.bulk_create([
        Transaction(user_id=a.user_id, kind='opening', account=a, amount=a.opening_balance,
                    description=f'{a.name} opened', category='other')
        for a in Account.objects.exclude(pk__in=has_one)
    ])


class Migration(migrations.Migration):
    dependencies = [('transactions', '0002_status_and_opening'), ('wallets', '0002_alter_account_kind')]
    operations = [migrations.RunPython(backfill, migrations.RunPython.noop)]
