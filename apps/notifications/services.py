# apps/notifications/services.py
from django.db import transaction

from apps.accounts.models import User
from apps.notifications.models import Notification
from apps.notifications.tasks import send_sms_notification_task


def notify_user(
    *,
    recipient: User,
    title: str,
    message: str,
    send_sms: bool = False,
) -> Notification:
    """
    Creates an in-app notification and optionally queues an async SMS after DB commit.
    """
    notification = Notification.objects.create(
        recipient=recipient,
        title=title,
        message=message,
    )
    if send_sms and recipient.is_active:
        sms_text = f"متادرس: {title}\n{message}"
        transaction.on_commit(
            lambda: send_sms_notification_task.delay(recipient.phone, sms_text)
        )
    return notification


def mark_all_as_read(*, user: User) -> int:
    return Notification.objects.filter(recipient=user, is_read=False).update(is_read=True)