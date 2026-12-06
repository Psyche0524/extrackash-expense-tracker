
from .models import Notification
from .push import send_push_notification


def create_user_notification(
    user,
    title,
    message,
    notification_type,
    link='/notifications/',
    event_key=None,
):
    # Prevent duplicate notifications.
    if event_key:
        notification, created = Notification.objects.get_or_create(
            event_key=event_key,
            defaults={
                'user': user,
                'title': title,
                'message': message,
                'notification_type': notification_type,
                'link': link,
            },
        )

        if not created:
            return notification

    else:
        notification = Notification.objects.create(
            user=user,
            title=title,
            message=message,
            notification_type=notification_type,
            link=link,
        )

    # Send a push notification if the user has an active subscription.
    try:
        send_push_notification(
            user=user,
            title=title,
            message=message,
            url=link,
        )
    except Exception as error:
        print(f'Notification push error: {error}')

    return notification
