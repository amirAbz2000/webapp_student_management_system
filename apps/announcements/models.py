from django.conf import settings
from django.db import models

from apps.core.models import AuditedModel, TimeStampedModel
from apps.core.validators import validate_excel_upload, validate_iranian_phone


class CallTaskStatus(models.TextChoices):
    OPEN = "open", "باز (آزاد)"
    MINE = "mine", "در دست پیگیری"
    DONE = "done", "تکمیل شده"


class AnnouncementBatch(AuditedModel):
    """Groups call tasks created together via Excel upload or single campaign."""

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    source_file = models.FileField(
        upload_to="announcements/excel/%Y/%m/",
        null=True,
        blank=True,
        validators=[validate_excel_upload],
    )
    suggested_minutes = models.PositiveSmallIntegerField(default=5)
    suggested_price_toman = models.BigIntegerField(default=0)

    class Meta:
        db_table = "announcements_batch"
        ordering = ["-created_at"]


class CallTask(TimeStampedModel):
    batch = models.ForeignKey(
        AnnouncementBatch,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="tasks",
    )
    target_phone = models.CharField(max_length=11, validators=[validate_iranian_phone], db_index=True)
    student_name = models.CharField(max_length=150, blank=True)
    assigned_supporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="claimed_call_tasks",
    )
    status = models.CharField(
        max_length=10,
        choices=CallTaskStatus.choices,
        default=CallTaskStatus.OPEN,
        db_index=True,
    )
    suggested_minutes = models.PositiveSmallIntegerField(default=5)
    suggested_price_toman = models.BigIntegerField(default=0)
    actual_minutes = models.PositiveSmallIntegerField(null=True, blank=True)
    outcome_note = models.TextField(blank=True)
    claimed_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        db_table = "announcements_call_task"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "assigned_supporter"]),
            models.Index(fields=["assigned_supporter", "completed_at"]),
        ]