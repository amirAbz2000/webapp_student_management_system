import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import User
from apps.planning.models import (
    AdvisorSession,
    DailyFeedback,
    StudyReport,
    StudyTask,
    TaraazScore,
)
from apps.students.models import StudentProfile

TEHRAN_TZ = ZoneInfo("Asia/Tehran")


def is_report_window_open(*,
        target_date: datetime.date,
        now: datetime.datetime | None = None) -> bool:
    """
    REPORT LOCK RULE:
    A student can report for `target_date` only until 07:00 Asia/Tehran the next day.
    """
    current_time = now or timezone.now()
    next_day = target_date + datetime.timedelta(days=1)
    deadline = datetime.datetime.combine(next_day, datetime.time(7, 0, 0), tzinfo=TEHRAN_TZ)
    return current_time <= deadline


def calculate_konkur_percent(*,
                             total_tests: int,
                             correct_tests: int,
                             wrong_tests: int) -> Decimal | None:
    if correct_tests + wrong_tests > total_tests:
        raise ValidationError(
            {"detail": "مجموع تعداد تست‌های صحیح و غلط نمی‌تواند بیشتر از کل تست‌ها باشد."}
        )
    if total_tests == 0:
        return None
    raw = ((correct_tests - (wrong_tests / 3)) / total_tests) * 100
    return Decimal(f"{raw:.2f}")


@transaction.atomic
def create_study_task(
    *,
    advisor: User,
    student_profile: StudentProfile,
    target_date: datetime.date,
    subject: str,
    topic: str,
    plan_type: str,
    planned_minutes: int,
    planned_tests: int,
) -> StudyTask:
    if student_profile.advisor_id != advisor.id:
        raise PermissionDenied("شما مشاور این دانش‌آموز نیستید.")

    return StudyTask.objects.create(
        student=student_profile,
        advisor=advisor,
        target_date=target_date,
        subject=subject,
        topic=topic,
        plan_type=plan_type,
        planned_minutes=planned_minutes,
        planned_tests=planned_tests,
    )


@transaction.atomic
def submit_study_report(
    *,
    student_user: User,
    task: StudyTask,
    actual_type: str,
    actual_minutes: int,
    total_tests: int,
    correct_tests: int,
    wrong_tests: int,
    description: str = "",
) -> StudyReport:
    if task.student.user_id != student_user.id:
        raise PermissionDenied("این برنامه متعلق به شما نیست.")

    if not is_report_window_open(target_date=task.target_date):
        raise ValidationError(
            {"detail": "مهلت ثبت گزارش این روز (ساعت ۷ صبح روز بعد) به پایان رسیده است."}
        )

    score_percent = calculate_konkur_percent(
        total_tests=total_tests,
        correct_tests=correct_tests,
        wrong_tests=wrong_tests,
    )

    report, _ = StudyReport.objects.update_or_create(
        task=task,
        defaults={
            "actual_type": actual_type,
            "actual_minutes": actual_minutes,
            "total_tests": total_tests,
            "correct_tests": correct_tests,
            "wrong_tests": wrong_tests,
            "score_percent": score_percent,
            "description": description,
        },
    )
    return report


@transaction.atomic
def log_advisor_session(
    *,
    advisor: User,
    student_profile: StudentProfile,
    session_date: datetime.date,
    note: str,
    next_session_date: datetime.date | None = None,
) -> AdvisorSession:
    if student_profile.advisor_id != advisor.id:
        raise PermissionDenied("شما مشاور این دانش‌آموز نیستید.")

    session = AdvisorSession.objects.create(
        student=student_profile,
        advisor=advisor,
        session_date=session_date,
        note=note,
    )
    if next_session_date:
        student_profile.next_session_date = next_session_date
        student_profile.save(update_fields=["next_session_date", "updated_at"])
    return session


@transaction.atomic
def upsert_daily_feedback(
    *,
    advisor: User,
    student_profile: StudentProfile,
    target_date: datetime.date,
    feedback_note: str,
) -> DailyFeedback:
    if student_profile.advisor_id != advisor.id:
        raise PermissionDenied("شما مشاور این دانش‌آموز نیستید.")

    feedback, _ = DailyFeedback.objects.update_or_create(
        student=student_profile,
        target_date=target_date,
        defaults={"advisor": advisor, "feedback_note": feedback_note},
    )
    return feedback


@transaction.atomic
def record_taraaz_score(
    *,
    advisor: User,
    student_profile: StudentProfile,
    exam_title: str,
    exam_date: datetime.date,
    score: int,
) -> TaraazScore:
    if student_profile.advisor_id != advisor.id:
        raise PermissionDenied("شما مشاور این دانش‌آموز نیستید.")
    if not (1000 <= score <= 10000):
        raise ValidationError({"score": "تراز باید بین ۱۰۰۰ تا ۱۰۰۰۰ باشد."})

    return TaraazScore.objects.create(
        student=student_profile,
        exam_title=exam_title,
        exam_date=exam_date,
        score=score,
    )