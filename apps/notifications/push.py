import json

from django.conf import settings
from pywebpush import webpush, WebPushException

from .models import PushSubscription


def send_push_notification(user, title, message, url='/'):
    subscriptions = PushSubscription.objects.filter(user=user)

    sent_count = 0
    failed_count = 0

    for subscription in subscriptions:
        try:
            webpush(
                subscription_info={
                    'endpoint': subscription.endpoint,
                    'keys': {
                        'p256dh': subscription.p256dh,
                        'auth': subscription.auth,
                    },
                },
                data=json.dumps({
                    'title': title,
                    'body': message,
                    'url': url,
                }),
                vapid_private_key=str(
                    settings.BASE_DIR / 'private_key.pem'
                ),
                vapid_claims=settings.VAPID_CLAIMS,
            )

            sent_count += 1

        except WebPushException as error:
            failed_count += 1
            print(f'Push notification failed: {error}')

            if error.response and error.response.status_code in (404, 410):
                subscription.delete()

    return sent_count, failed_count