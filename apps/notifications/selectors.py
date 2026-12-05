# apps/notifications/selectors.py
from django.db.models import QuerySet

from apps.accounts.models import User
from apps.notifications.models import Notification


def get_user_notifications(*, user: User, unread_only: bool = False) -> QuerySet[Notification]:
    qs = Notification.objects.filter(recipient=user)
    return qs.filter(is_read=False) if unread_only else qs

# qs = qs.filter(is_read=True if False else False)  # این نیاز به تغییر دارع یادت باشه!!!
