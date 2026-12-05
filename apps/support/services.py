import datetime
import re

from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import User, UserRole
from apps.billing.selectors import get_active_subscription
from apps.notifications.services import notify_user
from apps.students.models import StudentProfile
from apps.support.models import AdvisorEvaluation, MoodCategory, SupporterCallLog
from apps.support.selectors import get_weekly_call_quota_status

MONTH_KEY_REGEX = re.compile(r"^14\d{2}-(0[1-9]|1[0-2])$")


@transaction.atomic
def log_supporter_call(
    *,
    supporter: User,
    student_profile: StudentProfile,
    call_date: datetime.date,
    duration_minutes: int,
    mood: str,
    private_note: str = "",
) -> SupporterCallLog:
    if supporter.role != UserRole.SUPPORTER or student_profile.supporter_id != supporter.id:
        raise PermissionDenied("شما پشتیبان این دانش‌آموز نیستید.")

    active_sub = get_active_subscription(student=student_profile.user)
    if not active_sub or not active_sub.plan_pricing.plan.has_supporter:
        raise ValidationError({"detail": "اشتراک فعال دانش‌آموز شامل خدمات پشتیبان نیست."})

    quota_status = get_weekly_call_quota_status(
        student_profile=student_profile,
        reference_date=call_date,
    )
    if quota_status["completed_calls"] >= quota_status["weekly_quota"]:
        raise ValidationError(
            {"detail": f"سقف تماس هفتگی این دانش‌آموز ({quota_status['weekly_quota']} تماس) تکمیل شده است."}
        )

    call_log = SupporterCallLog.objects.create(
        student=student_profile,
        supporter=supporter,
        call_date=call_date,
        duration_minutes=duration_minutes,
        mood=mood,
        private_note=private_note,
    )

    # Alert the advisor if the student's mood is RED
    if mood == MoodCategory.RED and student_profile.advisor:
        notify_user(
            recipient=student_profile.advisor,
            title="هشدار وضعیت روحی دانش‌آموز (قرمز)",
            message=f"پشتیبان در تماس با {student_profile.user.full_name} وضعیت قرمز ثبت کرده است.",
            send_sms=True,
        )

    return call_log


@transaction.atomic
def upsert_advisor_evaluation(
    *,
    head_advisor: User,
    advisor_id: str,
    month_key: str,
    score: int,
    evaluation_note: str,
) -> AdvisorEvaluation:
    if head_advisor.role != UserRole.HEAD_ADVISOR:
        raise PermissionDenied("فقط سرمشاور مجاز به ثبت ارزیابی ماهانه مشاوران است.")

    if not MONTH_KEY_REGEX.match(month_key):
        raise ValidationError({"month_key": "فرمت ماه باید به صورت YYYY-MM شمسی باشد (مثال: 1405-09)."})

    advisor = (
        User.objects.select_related("staff_profile")
        .filter(id=advisor_id, role=UserRole.ADVISOR, is_active=True)
        .first()
    )
    if not advisor:
        raise ValidationError({"advisor_id": "مشاور یافت نشد."})

    head_specialty = getattr(getattr(head_advisor, "staff_profile", None), "specialty", None)
    if getattr(advisor.staff_profile, "specialty", None) != head_specialty:
        raise PermissionDenied("شما فقط می‌توانید مشاوران رشته تخصصی خود را ارزیابی کنید.")

    evaluation, _ = AdvisorEvaluation.objects.update_or_create(
        advisor=advisor,
        month_key=month_key,
        defaults={
            "head_advisor": head_advisor,
            "score": score,
            "evaluation_note": evaluation_note,
        },
    )
    return evaluation