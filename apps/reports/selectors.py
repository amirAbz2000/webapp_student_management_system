import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo
import jdatetime
from django.db.models import Avg, Count, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.accounts.models import User, UserRole
from apps.announcements.models import CallTask, CallTaskStatus
from apps.billing.models import Payment, PaymentStatus, Subscription, SubscriptionStatus
from apps.planning.models import StudyReport, StudyTask, TaraazScore
from apps.students.models import StudentLifecycleStatus, StudentProfile
from apps.support.models import AdvisorEvaluation, MoodCategory, SupporterCallLog

TEHRAN_TZ = ZoneInfo("Asia/Tehran")


def get_jalali_month_bounds(jalali_year: int, jalali_month: int) -> tuple[datetime.date, datetime.date, datetime.datetime, datetime.datetime]:
    """
    Returns (start_date, end_date_inclusive, start_dt_tehran, end_dt_exclusive_tehran)
    for a given Jalali year and month.
    """
    start_g = jdatetime.date(jalali_year, jalali_month, 1).togregorian()
    next_y, next_m = (jalali_year + 1, 1) if jalali_month == 12 else (jalali_year, jalali_month + 1)
    end_g_exclusive = jdatetime.date(next_y, next_m, 1).togregorian()
    end_g_inclusive = end_g_exclusive - datetime.timedelta(days=1)

    start_dt = datetime.datetime.combine(start_g, datetime.time.min, tzinfo=TEHRAN_TZ)
    end_dt = datetime.datetime.combine(end_g_exclusive, datetime.time.min, tzinfo=TEHRAN_TZ)
    return start_g, end_g_inclusive, start_dt, end_dt


def get_student_progress_report(
    *,
    student_profile: StudentProfile,
    start_date: datetime.date,
    end_date: datetime.date,
) -> dict:
    tasks_qs = StudyTask.objects.filter(
        student=student_profile,
        target_date__range=(start_date, end_date),
    )
    task_agg = tasks_qs.aggregate(
        total_tasks=Count("id"),
        reported_tasks=Count("report__id"),
        planned_minutes=Coalesce(Sum("planned_minutes"), 0),
        planned_tests=Coalesce(Sum("planned_tests"), 0),
    )

    report_agg = StudyReport.objects.filter(
        task__student=student_profile,
        task__target_date__range=(start_date, end_date),
    ).aggregate(
        actual_minutes=Coalesce(Sum("actual_minutes"), 0),
        total_tests=Coalesce(Sum("total_tests"), 0),
        correct_tests=Coalesce(Sum("correct_tests"), 0),
        wrong_tests=Coalesce(Sum("wrong_tests"), 0),
        avg_score_percent=Avg("score_percent"),
    )

    total_tasks = task_agg["total_tasks"]
    reported_tasks = task_agg["reported_tasks"]
    completion_rate = round((reported_tasks / total_tasks) * 100, 1) if total_tasks > 0 else 0.0

    taraaz_history = list(
        TaraazScore.objects.filter(
            student=student_profile,
            exam_date__range=(start_date, end_date),
        )
        .order_by("exam_date")
        .values("exam_title", "exam_date", "score")
    )

    avg_pct = report_agg["avg_score_percent"]
    return {
        "student_id": student_profile.id,
        "student_name": student_profile.user.full_name,
        "total_tasks": total_tasks,
        "reported_tasks": reported_tasks,
        "completion_rate_percent": completion_rate,
        "planned_minutes": task_agg["planned_minutes"],
        "actual_minutes": report_agg["actual_minutes"],
        "planned_tests": task_agg["planned_tests"],
        "actual_tests": report_agg["total_tests"],
        "avg_score_percent": round(Decimal(avg_pct), 2) if avg_pct is not None else None,
        "taraaz_history": taraaz_history,
    }


def get_advisor_workload_report(*, user: User) -> list[dict]:
    """
    Scoped by role:
    - General Manager sees all active advisors.
    - Head Advisor sees only advisors in their specialty.
    - Advisor sees only themselves.
    """
    seven_days_ago = timezone.localdate() - datetime.timedelta(days=7)

    advisors = User.objects.active().filter(role=UserRole.ADVISOR).select_related("staff_profile")
    if user.role == UserRole.HEAD_ADVISOR:
        specialty = getattr(getattr(user, "staff_profile", None), "specialty", None)
        advisors = advisors.filter(staff_profile__specialty=specialty) if specialty else advisors.none()
    elif user.role == UserRole.ADVISOR:
        advisors = advisors.filter(id=user.id)
    elif user.role != UserRole.GENERAL_MANAGER:
        return []

    latest_eval_subquery = (
        AdvisorEvaluation.objects.filter(advisor=OuterRef("pk"))
        .order_by("-month_key")
        .values("score")[:1]
    )

    annotated = advisors.annotate(
        active_students=Count(
            "advised_students",
            filter=Q(advised_students__lifecycle_status=StudentLifecycleStatus.ACTIVE, advised_students__is_active=True),
            distinct=True,
        ),
        tasks_last_7_days=Count(
            "created_tasks",
            filter=Q(created_tasks__target_date__gte=seven_days_ago),
            distinct=True,
        ),
        latest_evaluation_score=Subquery(latest_eval_subquery),
    )

    results = []
    for adv in annotated:
        profile = getattr(adv, "staff_profile", None)
        max_cap = profile.max_capacity if profile else 50
        utilization = round((adv.active_students / max_cap) * 100, 1) if max_cap > 0 else 0.0
        results.append(
            {
                "advisor_id": str(adv.id),
                "full_name": adv.full_name,
                "specialty": profile.specialty if profile else None,
                "active_students": adv.active_students,
                "max_capacity": max_cap,
                "utilization_percent": utilization,
                "tasks_last_7_days": adv.tasks_last_7_days,
                "latest_evaluation_score": adv.latest_evaluation_score,
            }
        )
    return results


def get_supporter_calls_report(
    *,
    user: User,
    start_date: datetime.date,
    end_date: datetime.date,
) -> list[dict]:
    supporters = User.objects.active().filter(role=UserRole.SUPPORTER)
    if user.role == UserRole.SUPPORTER:
        supporters = supporters.filter(id=user.id)
    elif user.role not in {UserRole.SUPPORT_MANAGER, UserRole.GENERAL_MANAGER}:
        return []

    start_dt = datetime.datetime.combine(start_date, datetime.time.min, tzinfo=TEHRAN_TZ)
    end_dt = datetime.datetime.combine(end_date + datetime.timedelta(days=1), datetime.time.min, tzinfo=TEHRAN_TZ)

    # Query 1: Regular student support calls
    regular_stats = {
        row["supporter_id"]: row
        for row in SupporterCallLog.objects.filter(
            supporter__in=supporters,
            call_date__range=(start_date, end_date),
        )
        .values("supporter_id")
        .annotate(
            regular_calls=Count("id"),
            regular_minutes=Coalesce(Sum("duration_minutes"), 0),
            mood_green=Count("id", filter=Q(mood=MoodCategory.GREEN)),
            mood_yellow=Count("id", filter=Q(mood=MoodCategory.YELLOW)),
            mood_red=Count("id", filter=Q(mood=MoodCategory.RED)),
        )
    }

    # Query 2: Completed announcement call tasks
    announcement_stats = {
        row["assigned_supporter_id"]: row
        for row in CallTask.objects.filter(
            assigned_supporter__in=supporters,
            status=CallTaskStatus.DONE,
            completed_at__gte=start_dt,
            completed_at__lt=end_dt,
        )
        .values("assigned_supporter_id")
        .annotate(
            announcement_calls=Count("id"),
            announcement_minutes=Coalesce(Sum("actual_minutes"), 0),
            announcement_commission_toman=Coalesce(Sum("suggested_price_toman"), 0),
        )
    }

    results = []
    for sup in supporters:
        reg = regular_stats.get(sup.id, {})
        ann = announcement_stats.get(sup.id, {})
        results.append(
            {
                "supporter_id": str(sup.id),
                "full_name": sup.full_name,
                "regular_calls": reg.get("regular_calls", 0),
                "regular_minutes": reg.get("regular_minutes", 0),
                "mood_breakdown": {
                    "green": reg.get("mood_green", 0),
                    "yellow": reg.get("mood_yellow", 0),
                    "red": reg.get("mood_red", 0),
                },
                "announcement_calls": ann.get("announcement_calls", 0),
                "announcement_minutes": ann.get("announcement_minutes", 0),
                "announcement_commission_toman": ann.get("announcement_commission_toman", 0),
            }
        )
    return results


def get_monthly_executive_rollup(*, jalali_year: int, jalali_month: int) -> dict:
    start_date, end_date, start_dt, end_dt = get_jalali_month_bounds(jalali_year, jalali_month)

    revenue_agg = Payment.objects.filter(
        status=PaymentStatus.VERIFIED,
        paid_at__gte=start_dt,
        paid_at__lt=end_dt,
    ).aggregate(
        total_revenue_toman=Coalesce(Sum("amount_toman"), 0),
        verified_payments=Count("id"),
    )

    subs_by_plan = list(
        Subscription.objects.filter(
            status=SubscriptionStatus.ACTIVE,
            starts_at__gte=start_dt,
            starts_at__lt=end_dt,
        )
        .values("plan_pricing__plan__code", "plan_pricing__plan__title")
        .annotate(count=Count("id"))
        .order_by("-count")
    )

    lifecycle_counts = {
        row["lifecycle_status"]: row["count"]
        for row in StudentProfile.objects.active()
        .values("lifecycle_status")
        .annotate(count=Count("id"))
    }

    study_minutes = (
        StudyReport.objects.filter(task__target_date__range=(start_date, end_date))
        .aggregate(total=Coalesce(Sum("actual_minutes"), 0))["total"]
    )
    support_calls = SupporterCallLog.objects.filter(call_date__range=(start_date, end_date)).count()

    return {
        "jalali_year": jalali_year,
        "jalali_month": jalali_month,
        "total_revenue_toman": revenue_agg["total_revenue_toman"],
        "verified_payments": revenue_agg["verified_payments"],
        "new_subscriptions_by_plan": [
            {"code": r["plan_pricing__plan__code"], "title": r["plan_pricing__plan__title"], "count": r["count"]}
            for r in subs_by_plan
        ],
        "students_by_lifecycle": {
            status_val: lifecycle_counts.get(status_val, 0)
            for status_val, _ in StudentLifecycleStatus.choices
        },
        "total_study_hours": round(study_minutes / 60, 1),
        "total_support_calls": support_calls,
    }