import uuid
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.db.models import Q

from apps.core.models import SoftDeleteModel, SoftDeleteQuerySet, TimeStampedModel
from apps.core.validators import validate_iranian_phone

class UserRole(models.TextChoices):
    STUDENT = "student", "دانش‌آموز"
    ADVISOR = "advisor", "مشاور"
    SUPPORTER = "supporter", "پشتیبان"
    HEAD_ADVISOR = "head_advisor", "سرمشاور"
    SUPPORT_MANAGER = "support_manager", "مدیر پشتیبانی"
    GENERAL_MANAGER = "general_manager", "مدیر کل"


class Specialty(models.TextChoices):
    TAJROBI = "tajrobi", "علوم تجربی"
    ENSANI = "ensani", "علوم انسانی"
    RIAZI = "riazi", "ریاضی و فیزیک"
    FARHANGIAN = "farhangian", "فرهنگیان"
    MOTAVASETEH_1 = "motavaseteh_1", "متوسطه اول"


class UserManager(BaseUserManager):
    def get_queryset(self):
        return SoftDeleteQuerySet(self.model, using=self._db)

    def active(self):
        return self.get_queryset().active()

    def create_user(self, phone: str, password: str | None = None, **extra_fields):
        if not phone:
            raise ValueError("Phone number is required.")
        validate_iranian_phone(phone)
        user = self.model(phone=phone, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, phone: str, password: str, **extra_fields):
        extra_fields.setdefault("role", UserRole.GENERAL_MANAGER)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(phone=phone, password=password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin, TimeStampedModel, SoftDeleteModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone = models.CharField(
        max_length=11,
        unique=True,
        validators=[validate_iranian_phone],
        db_index=True,
    )
    full_name = models.CharField(max_length=150, blank=True)
    role = models.CharField(
        max_length=25,
        choices=UserRole.choices,
        default=UserRole.STUDENT,
        db_index=True,
    )
    is_staff = models.BooleanField(default=False)

    objects = UserManager()

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = []

    class Meta:
        db_table = "accounts_user"
        indexes = [
            models.Index(fields=["role", "is_active"]),
        ]

    def __str__(self) -> str:
        return f"{self.phone} ({self.role})"


class StaffProfile(TimeStampedModel):
    """
    Holds specialty and capacity for Advisors, Head Advisors, and Supporters.
    Enforces that only ONE active Head Advisor can exist per Specialty.
    """

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="staff_profile",
    )
    specialty = models.CharField(
        max_length=25,
        choices=Specialty.choices,
        default="",
        null=True,  # <--- این دو را اضافه کنید
        blank=True,
        db_index=True,
    )
    is_head_advisor = models.BooleanField(default=False)
    max_capacity = models.PositiveIntegerField(default=50)
    university_major = models.CharField(max_length=120, blank=True, default="")
    university_name = models.CharField(max_length=150, blank=True, default="")
    national_id = models.CharField(max_length=10, blank=True, default="")
    alocom_link = models.URLField(max_length=300, blank=True, default="")
    bio = models.TextField(blank=True, default="", verbose_name="معرفی کوتاه / یادداشت پروفایل")

    class Meta:
        db_table = "accounts_staff_profile"
        constraints = [
            models.UniqueConstraint(
                fields=["specialty"],
                condition=Q(is_head_advisor=True),
                name="unique_head_advisor_per_specialty",
            )
        ]

    def __str__(self) -> str:
        return f"{self.user.phone} - {self.specialty or 'General'}"