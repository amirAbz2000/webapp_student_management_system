from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.models import TimeStampedModel
from apps.students.models import StudentProfile


class MoodCategory(models.TextChoices):
    GREEN = "green", "سبز (مطلوب)"
    YELLOW = "yellow", "زرد (نیاز به پیگیری)"
    RED = "red", "قرمز (هشدار)"


class SupporterCallLog(TimeStampedModel):
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="call_logs",
    )
    supporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="logged_calls",
    )
    call_date = models.DateField(db_index=True)
    duration_minutes = models.PositiveSmallIntegerField()
    mood = models.CharField(max_length=10, choices=MoodCategory.choices, db_index=True)
    private_note = models.TextField(blank=True)  # STRICTLY STAFF-ONLY

    class Meta:
        db_table = "support_call_log"
        ordering = ["-call_date", "-created_at"]
        indexes = [
            models.Index(fields=["student", "call_date"]),
            models.Index(fields=["supporter", "call_date"]),
        ]


class AdvisorEvaluation(TimeStampedModel):
    """Monthly evaluation written by a Head Advisor for an Advisor in their specialty."""

    advisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_evaluations",
    )
    head_advisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="written_evaluations",
    )
    month_key = models.CharField(max_length=7, db_index=True)  # Jalali YYYY-MM e.g. '1405-09'
    score = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(100)]
    )
    evaluation_note = models.TextField()

    class Meta:
        db_table = "support_advisor_evaluation"
        ordering = ["-month_key", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["advisor", "month_key"],
                name="unique_advisor_evaluation_per_month",
            )
        ]