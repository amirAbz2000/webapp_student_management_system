from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q

from apps.core.models import TimeStampedModel
from apps.students.models import StudentProfile


class PlanType(models.TextChoices):
    STUDY = "study", "مطالعه"
    TEST = "test", "تست‌زنی"
    REVIEW = "review", "مرور"
    COMPENSATORY = "compensatory", "جبرانی"


class StudyTask(TimeStampedModel):
    student = models.ForeignKey(
        StudentProfile, on_delete=models.CASCADE,
        related_name="study_tasks")
    advisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_tasks",
    )
    target_date = models.DateField(db_index=True)
    subject = models.CharField(max_length=100)  # e.g., زیست‌شناسی
    topic = models.CharField(max_length=200)    # e.g., فصل ۳ دهم
    plan_type = models.CharField(max_length=20, choices=PlanType.choices, default=PlanType.STUDY)
    planned_minutes = models.PositiveIntegerField(default=0)
    planned_tests = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "planning_study_task"
        ordering = ["target_date", "id"]
        indexes = [
            models.Index(fields=["student", "target_date"]),
        ]


class StudyReport(TimeStampedModel):
    task = models.OneToOneField(StudyTask, on_delete=models.CASCADE, related_name="report")
    actual_type = models.CharField(max_length=20, choices=PlanType.choices)
    actual_minutes = models.PositiveIntegerField(default=0)
    total_tests = models.PositiveIntegerField(default=0)
    correct_tests = models.PositiveIntegerField(default=0)
    wrong_tests = models.PositiveIntegerField(default=0)
    score_percent = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    description = models.TextField(blank=True)

    class Meta:
        db_table = "planning_study_report"
        constraints = [
            models.CheckConstraint(
                condition=Q(correct_tests__lte=F("total_tests"))
                          & Q(wrong_tests__lte=F("total_tests")),
                name="tests_not_exceed_total",
            )
        ]


class DailyFeedback(TimeStampedModel):
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="daily_feedbacks")
    advisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True)
    target_date = models.DateField(db_index=True)
    feedback_note = models.TextField()

    class Meta:
        db_table = "planning_daily_feedback"
        constraints = [
            models.UniqueConstraint(
                fields=["student", "target_date"],
                name="unique_feedback_per_student_day",
            )
        ]


class AdvisorSession(TimeStampedModel):
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="advisor_sessions")
    advisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True)
    session_date = models.DateField(db_index=True)
    note = models.TextField()

    class Meta:
        db_table = "planning_advisor_session"
        ordering = ["-session_date", "-id"]


class TaraazScore(TimeStampedModel):
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="taraaz_scores")
    exam_title = models.CharField(max_length=100)  # e.g., قلم‌چی ۱۴ آبان
    exam_date = models.DateField(db_index=True)
    score = models.PositiveIntegerField(
        validators=[MinValueValidator(1000), MaxValueValidator(10000)]
    )

    class Meta:
        db_table = "planning_taraaz_score"
        ordering = ["-exam_date", "-id"]