import uuid
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction as db
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.core.utils import _add_months, _delete
from apps.transactions.forms import TransactionForm
from apps.transactions.models import Transaction
from apps.wallets.forms import TransferForm

from apps.notifications.services import create_user_notification



def request_id(request):
    """One-time id for a new-entry form; kept on re-render so a retry after an error still counts as one."""
    return request.POST.get('request_id') or uuid.uuid4()


def save_once(request, tx):
    """Save tx unless this form was already submitted (double tap, refresh, back+resubmit)."""
    try:
        tx.request_id = uuid.UUID(request.POST.get('request_id', ''))
    except ValueError:
        tx.request_id = None  # old page without the id: save normally
    try:
        with db.atomic():
            tx.save()
        return True
    except IntegrityError:
        return False


def notify_deposit(tx):
    """Tell the user money arrived, with the new balance. Only ever called for confirmed deposits;
    the event key makes a repeat call a no-op."""
    where = f' to {tx.account.name}. New balance: ₱{tx.account.balance:,.2f}' if tx.account else ''
    create_user_notification(
        user=tx.user, title='Money added',
        message=f'₱{tx.amount:,.2f} from {tx.description} was added{where}.',
        notification_type='transaction', link=f'/activity/{tx.pk}/', event_key=f'deposit-{tx.pk}',
    )


def change_status(new, **match):
    """Pending → confirmed or failed, one way only. The filtered update is race-safe: of two taps, one wins.
    A confirmed deposit notifies its owner. Returns True if this call made the change."""
    if new not in ('confirmed', 'failed'):
        raise Http404
    tx = get_object_or_404(Transaction.all_objects, **match)
    if not Transaction.all_objects.filter(pk=tx.pk, status='pending').update(status=new):
        return False
    if new == 'confirmed' and tx.kind == 'income':
        notify_deposit(Transaction.objects.select_related('account', 'user').get(pk=tx.pk))
    return True


@login_required
@require_POST
def transaction_status(request, pk):
    """The owner marks a pending deposit as received or failed."""
    new = request.POST.get('status')
    changed = change_status(new, pk=pk, user=request.user)
    messages.success(request, {'confirmed': 'Marked as received.', 'failed': 'Marked as failed.'}[new] if changed else 'Already updated.')
    return redirect('transaction', pk=pk)


@login_required
def activity(request):
    """History: filter by text, date, type, account or tag; grouped by day with totals."""
    f = request.GET
    txs = Transaction.all_objects.filter(user=request.user).select_related('account', 'to_account')
    if f.get('q'):
        q = f['q'].strip()
        txs = txs.filter(Q(description__icontains=q) | Q(note__icontains=q) | Q(amount__icontains=q) | Q(category__icontains=q))
    if f.get('date'):
        txs = txs.filter(date=f['date'])
    if f.get('kind') in ('expense', 'income', 'transfer', 'opening'):
        txs = txs.filter(kind=f['kind'])
    if f.get('account', '').isdigit():
        txs = txs.filter(Q(account_id=f['account']) | Q(to_account_id=f['account']))
    if f.get('tag'):
        txs = txs.filter(tags__icontains=f['tag'])
    days = {}
    for t in txs:
        day = days.setdefault(t.date, {'date': t.date, 'items': [], 'out': Decimal(0), 'in': Decimal(0)})
        day['items'].append(t)
        if t.status != 'confirmed':
            continue
        if t.kind == 'expense':
            day['out'] += t.amount
        elif t.kind == 'income':
            day['in'] += t.amount
    return render(request, 'history.html', {
        'days': days.values(), 'f': f, 'accounts': request.user.accounts.all(), 'filtered': any(f.values()),
        'today': timezone.localdate(),
        'tab': 'activity',
    })


@login_required
def add_transaction(request):
    user = request.user
    if not user.accounts.exists():
        messages.info(request, 'Add an account first.')
        return redirect('account_new')
    form = TransactionForm(user, request.POST or None, request.FILES or None, initial={
        'kind': request.GET.get('kind', Transaction.EXPENSE),
        'account': user.accounts.first(),
    })
    if form.is_valid():
        tx = form.save(commit=False)
        tx.user = user
        if tx.kind == Transaction.INCOME and form.cleaned_data.get('pending'):
            tx.status = 'pending'
        if not save_once(request, tx):
            messages.info(request, 'Already saved.')
            return redirect('activity')

        if tx.kind == Transaction.EXPENSE:
            create_user_notification(
                user=user,
                title='New Expense',
                message=f'You recorded an expense of ₱{tx.amount:,.2f} for {tx.description}.',
                notification_type='transaction',
                link='/notifications/',
            )
        elif tx.status == 'confirmed':
            notify_deposit(tx)

        data = form.cleaned_data
        
        if data.get('recurring'):
            user.planned.create(kind=tx.kind, name=tx.description, amount=tx.amount, category=tx.category,
                                account=tx.account, next_date=_add_months(tx.date, 1), repeat='monthly')
        if data.get('owed_amount'):
            user.debts.create(kind='receivable', name=data['owed_by'], total=data['owed_amount'],
                              monthly=data['owed_amount'], account=tx.account, note=f'For {tx.description}')
        messages.success(request, 'Income saved.' if tx.kind == 'income' else 'Expense saved.')
        return redirect('activity')
    return render(request, 'add.html', {'form': form, 'tab': 'activity', 'scan': 'scan' in request.GET,
                                        'request_id': request_id(request)})


@login_required
def transaction_photo(request, pk):
    tx = get_object_or_404(Transaction.all_objects, pk=pk, user=request.user)
    if not tx.photo:
        raise Http404
    return FileResponse(tx.photo.open('rb'))


@login_required
def transaction_detail(request, pk):
    tx = get_object_or_404(Transaction.all_objects, pk=pk, user=request.user)
    return render(request, 'transaction.html', {'t': tx, 'tab': 'activity'})


@login_required
def transaction_edit(request, pk):
    tx = get_object_or_404(Transaction.all_objects, pk=pk, user=request.user)
    if tx.kind == 'opening':  # starting balance is changed on the account itself
        return redirect('account_edit', pk=tx.account_id) if tx.account_id else redirect('transaction', pk=tx.pk)
    is_transfer = tx.kind == 'transfer'
    form_class = TransferForm if is_transfer else TransactionForm
    form = form_class(request.user, request.POST or None, request.FILES or None, instance=tx)
    if form.is_valid():
        form.save()
        messages.success(request, 'Saved.')
        return redirect('transaction', pk=tx.pk)
    return render(request, 'transfer.html' if is_transfer else 'add.html', {'form': form, 'tab': 'activity'})


@login_required
@require_POST
def transaction_delete(request, pk):
    return _delete(request, get_object_or_404(Transaction.all_objects, pk=pk, user=request.user), 'activity', 'Transaction')
