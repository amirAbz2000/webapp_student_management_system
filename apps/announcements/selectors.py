# apps/announcements/selectors.py
import datetime

from django.db.models import Count, Q, QuerySet, Sum

from apps.accounts.models import User, UserRole
from apps.announcements.models import CallTask, CallTaskStatus


def get_visible_call_tasks(*, user: User, status_filter: str | None = None) -> QuerySet[CallTask]:
    qs = CallTask.objects.select_related("batch", "assigned_supporter")

    if user.role in {UserRole.SUPPORT_MANAGER, UserRole.GENERAL_MANAGER}:
        pass
    elif user.role == UserRole.SUPPORTER:
        # Supporters see all OPEN tasks + tasks assigned to themselves
        qs = qs.filter(Q(status=CallTaskStatus.OPEN) | Q(assigned_supporter=user))
    else:
        return qs.none()

    if status_filter:
        qs = qs.filter(status=status_filter)
    return qs


def get_supporter_monthly_announcement_report(
    *,
    start_dt: datetime.datetime,
    end_dt: datetime.datetime,
    supporter_id: str | None = None,
) -> list[dict]:
    qs = CallTask.objects.filter(
        status=CallTaskStatus.DONE,
        completed_at__gte=start_dt,
        completed_at__lt=end_dt,
    )
    if supporter_id:
        qs = qs.filter(assigned_supporter_id=supporter_id)

    return list(
        qs.values("assigned_supporter_id", "assigned_supporter__full_name")
        .annotate(
            completed_tasks=Count("id"),
            total_actual_minutes=Sum("actual_minutes"),
            total_suggested_price_toman=Sum("suggested_price_toman"),
        )
        .order_by("-completed_tasks")
    )