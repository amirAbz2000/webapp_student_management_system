from django.conf import settings
from django.db import models

from apps.accounts.models import Specialty
from apps.core.models import SoftDeleteModel, TimeStampedModel
from apps.core.validators import validate_iranian_national_id, validate_iranian_phone


class StudentLifecycleStatus(models.TextChoices):
    NEW = "new", "جدید (در انتظار تخصیص)"
    ACTIVE = "active", "فعال"
    INACTIVE = "inactive", "غیرفعال"


class ExamType(models.TextChoices):
    QALAMCHI = "qalamchi", "قلم‌چی"
    GAJ = "gaj", "گاج"
    MAZ = "maz", "ماز"
    SANJESH = "sanjesh", "سنجش"
    SCHOOL = "school", "امتحانات مدرسه"
    OTHER = "other", "سایر"


class StudentProfile(TimeStampedModel, SoftDeleteModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="student_profile",
    )
    national_id = models.CharField(
        max_length=10,
        unique=True,
        null=True,
        blank=True,
        validators=[validate_iranian_national_id],
    )
    parent_phone = models.CharField(
        max_length=11,
        blank=True,
        validators=[validate_iranian_phone],
    )
    grade = models.CharField(max_length=30, blank=True)  # e.g., دوازدهم، یازدهم، پشت‌کنکور
    specialty = models.CharField(
        max_length=25,
        choices=Specialty.choices,
        default="unknown",
        blank=True,
        db_index=True,
    )
    exam_type = models.CharField(
        max_length=20,
        choices=ExamType.choices,
        default=ExamType.QALAMCHI,
    )
    lifecycle_status = models.CharField(
        max_length=15,
        choices=StudentLifecycleStatus.choices,
        default=StudentLifecycleStatus.NEW,
        db_index=True,
    )
    is_profile_complete = models.BooleanField(default=False, db_index=True)

    # Real ForeignKeys to staff users
    advisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="advised_students",
    )
    supporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supported_students",
    )
    next_session_date = models.DateField(null=True, blank=True, db_index=True)
    next_session_time = models.CharField(max_length=10, blank=True, default="18:00")

    class Meta:
        db_table = "students_student_profile"
        indexes = [
            models.Index(fields=["specialty", "lifecycle_status"]),
            models.Index(fields=["advisor", "lifecycle_status"]),
            models.Index(fields=["supporter", "lifecycle_status"]),
        ]

    def __str__(self) -> str:
        return f"{self.user.full_name or self.user.phone} ({self.lifecycle_status})"


class AssignmentLog(TimeStampedModel):
    """Audit trail whenever an advisor or supporter is assigned/changed."""

    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name="assignment_logs")
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="performed_assignments",
    )
    advisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    supporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = "students_assignment_log"