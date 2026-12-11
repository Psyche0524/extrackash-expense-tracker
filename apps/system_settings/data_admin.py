"""'Edit data' in the admin panel: Django admin's list / search / add / edit / delete, in the app's own design.

It shows the same models Django admin has registered (each app's admin.py), with their list columns and search
fields, so registering a model there makes it appear here too. Every change is logged like in Django admin.
"""
from django import forms
from django.contrib import admin, messages
from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.contrib.admin.utils import display_for_value, lookup_field
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import SetPasswordForm, UserCreationForm
from django.core.exceptions import FieldDoesNotExist
from django.core.paginator import Paginator
from django.db import models, transaction
from django.db.models import ProtectedError, Q
from django.forms import modelform_factory
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

User = get_user_model()
USER_FIELDS = ['username', 'first_name', 'last_name', 'email', 'is_active', 'is_staff', 'is_superuser']
# Phone-friendly pickers for date and time fields.
PICKERS = {models.DateField: (forms.DateInput, 'date', '%Y-%m-%d'), models.TimeField: (forms.TimeInput, 'time', '%H:%M'),
           models.DateTimeField: (forms.DateTimeInput, 'datetime-local', '%Y-%m-%dT%H:%M')}


def _registered():
    """{(app_label, model_name): (model, model_admin)} for every model Django admin knows."""
    return {(m._meta.app_label, m._meta.model_name): (m, ma) for m, ma in admin.site._registry.items()}


def _get_model(app, model):
    try:
        return _registered()[(app, model)]
    except KeyError:
        raise Http404


def _rows(model):
    """All rows, including ones a model's default manager hides (e.g. pending or failed transactions)."""
    return model._base_manager.all()


def _form_class(model, obj=None):
    if model is User:
        return UserCreationForm if obj is None else modelform_factory(User, fields=USER_FIELDS)

    def field_for(f, **kwargs):
        if type(f) in PICKERS:
            widget, kind, fmt = PICKERS[type(f)]
            kwargs['widget'] = widget(attrs={'type': kind}, format=fmt)
        field = f.formfield(**kwargs)
        if isinstance(field, forms.ModelChoiceField):  # list every row, not just what a default manager shows
            field.queryset = _rows(field.queryset.model)
        return field

    return modelform_factory(model, fields='__all__', formfield_callback=field_for)


def _log(request, obj, flag, message=''):
    LogEntry.objects.log_actions(request.user.pk, [obj], flag, change_message=message, single_object=True)


def data_index(request):
    groups = {}
    for (app, name), (model, _) in sorted(_registered().items(), key=lambda i: (i[1][0]._meta.app_config.verbose_name, i[1][0]._meta.verbose_name_plural)):
        groups.setdefault(model._meta.app_config.verbose_name, []).append(
            {'app': app, 'model': name, 'name': str(model._meta.verbose_name_plural).capitalize(), 'count': _rows(model).count()})
    recent = LogEntry.objects.select_related('user', 'content_type')[:10]
    return render(request, 'admin_data.html', {'groups': groups.items(), 'recent': recent, 'tab': 'plan'})


def data_list(request, app, model):
    model_cls, model_admin = _get_model(app, model)
    rows = _rows(model_cls)
    q = request.GET.get('q', '').strip()
    if q and model_admin.search_fields:
        cond = Q()
        for name in model_admin.search_fields:
            cond |= Q(**{f'{name.lstrip("^=@")}__icontains': q})
        rows = rows.filter(cond)
    columns = [c for c in model_admin.list_display if c != '__str__'][:4]
    page = Paginator(rows.order_by(*(model_cls._meta.ordering or ['-pk'])), 50).get_page(request.GET.get('page'))
    headers = []
    for c in columns:
        try:
            headers.append(model_cls._meta.get_field(c).verbose_name)
        except FieldDoesNotExist:
            headers.append(c.replace('_', ' '))
    items = []
    for obj in page:
        cells = []
        for c in columns:
            try:
                _, _, value = lookup_field(c, obj, model_admin)
            except (AttributeError, FieldDoesNotExist):
                value = ''
            cells.append(display_for_value(value, '—', boolean=isinstance(value, bool)))
        items.append({'obj': obj, 'cells': list(zip(headers, cells))})
    return render(request, 'admin_data_list.html', {
        'app': app, 'model': model, 'name': str(model_cls._meta.verbose_name_plural).capitalize(),
        'single': model_cls._meta.verbose_name, 'page': page, 'items': items,
        'q': q, 'searchable': bool(model_admin.search_fields), 'tab': 'plan',
    })


def data_edit(request, app, model, pk=None):
    model_cls, _ = _get_model(app, model)
    obj = None
    if pk is not None:
        obj = _rows(model_cls).filter(pk=pk).first()
        if obj is None:
            raise Http404
    form_class = _form_class(model_cls, obj)
    form = form_class(request.POST or None, request.FILES or None, instance=obj)
    if form.is_valid():
        if obj is not None and obj == request.user and not (form.cleaned_data.get('is_superuser') and form.cleaned_data.get('is_active')):
            form.add_error(None, "You can't remove your own admin access or deactivate yourself.")
        else:
            saved = form.save()
            _log(request, saved, CHANGE if obj else ADDITION, 'Changed ' + ', '.join(form.changed_data) if obj else '')
            messages.success(request, f'{saved} saved.')
            return redirect('data_edit', app=app, model=model, pk=saved.pk)
    return render(request, 'admin_data_form.html', {
        'app': app, 'model': model, 'obj': obj, 'form': form, 'single': model_cls._meta.verbose_name,
        'name': str(model_cls._meta.verbose_name_plural).capitalize(), 'is_user': model_cls is User,
        'is_me': obj == request.user, 'multipart': form.is_multipart(), 'tab': 'plan',
    })


@require_POST
def data_delete(request, app, model, pk):
    model_cls, _ = _get_model(app, model)
    obj = _rows(model_cls).filter(pk=pk).first()
    if obj is None:
        raise Http404
    if obj == request.user:
        messages.error(request, "You can't delete your own account here.")
        return redirect('data_edit', app=app, model=model, pk=pk)
    label = str(obj)
    try:
        with transaction.atomic():  # the log entry only stays if the delete really happens
            _log(request, obj, DELETION)
            obj.delete()
    except ProtectedError:
        messages.error(request, f"{label} is still used by other records, so it can't be deleted.")
        return redirect('data_edit', app=app, model=model, pk=pk)
    messages.success(request, f'{label} deleted.')
    return redirect('data_list', app=app, model=model)


def data_password(request, pk):
    person = _rows(User).filter(pk=pk).first()
    if person is None:
        raise Http404
    form = SetPasswordForm(person, request.POST or None)
    if form.is_valid():
        form.save()
        _log(request, person, CHANGE, 'Changed password')
        messages.success(request, f'Password for {person} changed.')
        return redirect('data_edit', app=User._meta.app_label, model=User._meta.model_name, pk=pk)
    return render(request, 'admin_data_form.html', {
        'app': User._meta.app_label, 'model': User._meta.model_name, 'obj': person, 'form': form,
        'single': 'password', 'name': 'Users', 'password_page': True, 'tab': 'plan',
    })
