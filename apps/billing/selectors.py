from django.utils import timezone

from apps.accounts.models import User
from apps.billing.models import Subscription, SubscriptionStatus


def get_active_subscription(*, student: User) -> Subscription | None:
    return (
        Subscription.objects.active()
        .select_related("plan_pricing__plan")
        .filter(
            student=student,
            status=SubscriptionStatus.ACTIVE,
            expires_at__gt=timezone.now(),
        )
        .order_by("-expires_at")
        .first()
    )


def has_active_subscription(*, student: User) -> bool:
    return (
        Subscription.objects.active()
        .filter(
            student=student,
            status=SubscriptionStatus.ACTIVE,
            expires_at__gt=timezone.now(),
        )
        .exists()
    )