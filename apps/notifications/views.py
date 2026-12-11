
import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from .models import Notification, PushSubscription
from .push import send_push_notification 


@login_required
def notification_list(request):
    notifications = request.user.notifications.all()

    unread_count = notifications.filter(is_read=False).count()

    return render(request, 'notifications.html', {
        'notifications': notifications,
        'unread_count': unread_count,
        'tab': 'notifications',
    })


@login_required
@require_POST
def mark_as_read(request, pk):
    notification = get_object_or_404(
        Notification,
        pk=pk,
        user=request.user
    )

    notification.is_read = True
    notification.save(update_fields=['is_read'])

    messages.success(request, 'Notification marked as read.')

    return redirect('notifications:list')


@login_required
@require_POST
def mark_all_as_read(request):
    request.user.notifications.filter(is_read=False).update(is_read=True)

    messages.success(request, 'All notifications marked as read.')

    return redirect('notifications:list')


@login_required
@require_POST
def delete_notification(request, pk):
    notification = get_object_or_404(
        Notification,
        pk=pk,
        user=request.user
    )

    notification.delete()

    messages.success(request, 'Notification deleted.')

    return redirect('notifications:list')


@require_GET
def vapid_public_key(request):
    return JsonResponse({
        'publicKey': settings.VAPID_PUBLIC_KEY
    })


@login_required
@require_POST
def subscribe_push(request):
    try:
        data = json.loads(request.body)
        keys = data.get('keys', {})

        endpoint = data.get('endpoint')
        p256dh = keys.get('p256dh')
        auth = keys.get('auth')

        if not all([endpoint, p256dh, auth]):
            return JsonResponse({
                'error': 'Incomplete push subscription data.'
            }, status=400)

        PushSubscription.objects.update_or_create(
            endpoint=endpoint,
            defaults={
                'user': request.user,
                'p256dh': p256dh,
                'auth': auth,
            }
        )

        return JsonResponse({
            'message': 'Push subscription saved successfully.'
        }, status=201)

    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({
            'error': 'Invalid JSON data.'
        }, status=400)

@login_required
@require_POST
def unsubscribe_push(request):
    try:
        data = json.loads(request.body)
        endpoint = data.get('endpoint')

        if not endpoint:
            return JsonResponse({
                'error': 'Missing subscription endpoint.'
            }, status=400)

        PushSubscription.objects.filter(
            user=request.user,
            endpoint=endpoint
        ).delete()

        return JsonResponse({
            'message': 'Push subscription removed.'
        })

    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({
            'error': 'Invalid JSON data.'
        }, status=400)

@login_required
@require_POST
def test_push_notification(request):
    if not request.user.push_subscriptions.exists():
        return JsonResponse({
            'error': 'Please enable Push Notifications first.'
        }, status=400)

    try:
        sent_count, failed_count = send_push_notification(
            user=request.user,
            title='Extrackash Test',
            message='Great! Your push notifications are working.',
            url='/notifications/'
        )

        if sent_count == 0:
            return JsonResponse({
                'error': 'The push service could not deliver the notification.',
                'failed': failed_count
            }, status=502)

        return JsonResponse({
            'message': 'Test notification sent successfully!',
            'sent': sent_count,
            'failed': failed_count
        })

    except Exception as error:
        print(f'Test push error: {error}')
        return JsonResponse({
            'error': 'Something went wrong while sending the notification.'
        }, status=500)