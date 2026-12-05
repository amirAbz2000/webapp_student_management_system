import datetime

from django.db.models import Count, QuerySet

from apps.accounts.models import User, UserRole
from apps.billing.selectors import get_active_subscription
from apps.students.models import StudentProfile
from apps.support.models import MoodCategory, SupporterCallLog


def get_iranian_week_bounds(target_date: datetime.date) -> tuple[datetime.date, datetime.date]:
    """
    Returns (Saturday, Friday) for the Iranian week containing `target_date`.
    Python weekday(): Mon=0 .. Fri=4, Sat=5, Sun=6.
    """
    days_since_saturday = (target_date.weekday() - 5) % 7
    week_start = target_date - datetime.timedelta(days=days_since_saturday)
    week_end = week_start + datetime.timedelta(days=6)
    return week_start, week_end


def get_visible_call_logs(*, user: User, student_profile: StudentProfile | None = None) -> QuerySet[SupporterCallLog]:
    qs = SupporterCallLog.objects.select_related("student__user", "supporter")
    if student_profile:
        qs = qs.filter(student=student_profile)

    if user.role in {UserRole.GENERAL_MANAGER, UserRole.SUPPORT_MANAGER}:
        return qs
    if user.role == UserRole.HEAD_ADVISOR:
        specialty = getattr(getattr(user, "staff_profile", None), "specialty", None)
        return qs.filter(student__specialty=specialty) if specialty else qs.none()
    if user.role == UserRole.ADVISOR:
        return qs.filter(student__advisor=user)
    if user.role == UserRole.SUPPORTER:
        return qs.filter(supporter=user)
    if user.role == UserRole.STUDENT:
        return qs.filter(student__user=user)
    return qs.none()


def get_weekly_call_quota_status(*, student_profile: StudentProfile, reference_date: datetime.date) -> dict:
    week_start, week_end = get_iranian_week_bounds(reference_date)
    active_sub = get_active_subscription(student=student_profile.user)
    weekly_quota = active_sub.plan_pricing.plan.weekly_call_quota if active_sub else 0

    completed_calls = SupporterCallLog.objects.filter(
        student=student_profile,
        call_date__range=(week_start, week_end),
    ).count()

    return {
        "week_start": week_start,
        "week_end": week_end,
        "weekly_quota": weekly_quota,
        "completed_calls": completed_calls,
        "remaining_calls": max(weekly_quota - completed_calls, 0),
    }


def get_mood_donut_breakdown(*, user: User, start_date: datetime.date | None = None, end_date: datetime.date | None = None) -> dict:
    qs = get_visible_call_logs(user=user)
    if start_date:
        qs = qs.filter(call_date__gte=start_date)
    if end_date:
        qs = qs.filter(call_date__lte=end_date)

    rows = qs.values("mood").annotate(total=Count("id"))
    counts = {choice: 0 for choice, _ in MoodCategory.choices}
    for row in rows:
        counts[row["mood"]] = row["total"]
    return {"counts": counts, "total_calls": sum(counts.values())}