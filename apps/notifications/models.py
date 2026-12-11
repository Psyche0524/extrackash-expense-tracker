from django.db import models

from apps.core.utils import USER


class Notification(models.Model):

    TYPES = [
        ('bill_new', 'New Bill'),
        ('bill_update', 'Bill Updated'),
        ('bill_paid', 'Bill Paid'),
        ('bill_due', 'Upcoming Bill'),
        ('bill_overdue', 'Overdue Bill'),
        ('transaction', 'Transaction'),
        ('credit_card', 'Credit Card Reminder'),
        ('account', 'Account Activity'),
    ]

    user = models.ForeignKey(
        USER,
        on_delete=models.CASCADE,
        related_name='notifications'
    )

    title = models.CharField(max_length=100)

    message = models.TextField()

    notification_type = models.CharField(
        max_length=20,
        choices=TYPES
    )

    is_read = models.BooleanField(default=False)

    link = models.CharField(max_length=255, blank=True)

    event_key = models.CharField(max_length=200, unique=True, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title



class PushSubscription(models.Model):

    user = models.ForeignKey(
        USER,
        on_delete=models.CASCADE,
        related_name='push_subscriptions'
    )

    endpoint = models.TextField(unique=True)

    p256dh = models.CharField(max_length=255)

    auth = models.CharField(max_length=255)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Push subscription for {self.user}"
