from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import User, UserRole
from apps.billing.selectors import get_active_subscription
from apps.core.validators import validate_iranian_national_id, validate_iranian_phone
from apps.students.models import AssignmentLog, StudentLifecycleStatus, StudentProfile


@transaction.atomic
def complete_student_profile(
    *,
    student_user: User,
    full_name: str,
    national_id: str,
    parent_phone: str,
    grade: str,
    specialty: str,
    exam_type: str,
) -> StudentProfile:
    if student_user.role != UserRole.STUDENT:
        raise PermissionDenied("فقط دانش‌آموزان می‌توانند پروفایل دانش‌آموزی تکمیل کنند.")

    from django.core.exceptions import ValidationError as DjangoValidationError

    try:
        validate_iranian_national_id(national_id)
    except DjangoValidationError as exc:
        raise ValidationError({"national_id": exc.messages or ["کد ملی معتبر نیست."]}) from exc

    try:
        validate_iranian_phone(parent_phone)
    except DjangoValidationError as exc:
        raise ValidationError({"parent_phone": exc.messages or ["شماره تماس معتبر نیست."]}) from exc

    if StudentProfile.objects.filter(national_id=national_id).exclude(user=student_user).exists():
        raise ValidationError({"national_id": "این کد ملی قبلاً ثبت شده است."})

    student_user.full_name = full_name
    student_user.save(update_fields=["full_name", "updated_at"])

    profile, _ = StudentProfile.objects.get_or_create(user=student_user)
    profile.national_id = national_id
    profile.parent_phone = parent_phone
    profile.grade = grade
    profile.specialty = specialty
    profile.exam_type = exam_type
    profile.is_profile_complete = True
    profile.save()
    return profile


@transaction.atomic
def assign_staff_to_student(
    *,
    actor: User,
    student_profile: StudentProfile,
    advisor_id: str,
    supporter_id: str | None = None,
    note: str = "",
) -> StudentProfile:
    """
    Head Advisor (of matching specialty) or General Manager assigns Advisor + optional Supporter.
    """
    if actor.role == UserRole.HEAD_ADVISOR:
        head_specialty = getattr(getattr(actor, "staff_profile", None), "specialty", None)
        if head_specialty != student_profile.specialty:
            raise PermissionDenied("شما فقط مجاز به تخصیص مشاور برای دانش‌آموزان رشته خود هستید.")
    elif actor.role != UserRole.GENERAL_MANAGER:
        raise PermissionDenied("دسترسی مجاز نیست.")

    active_sub = get_active_subscription(student=student_profile.user)
    if not active_sub:
        raise ValidationError({"detail": "دانش‌آموز اشتراک فعال ندارد."})

    advisor = (
        User.objects.select_related("staff_profile")
        .filter(id=advisor_id, role=UserRole.ADVISOR, is_active=True)
        .first()
    )
    if not advisor:
        raise ValidationError({"advisor_id": "مشاور انتخاب شده معتبر نیست."})

    if getattr(advisor.staff_profile, "specialty", None) != student_profile.specialty:
        raise ValidationError({"advisor_id": "رشته تخصصی مشاور با رشته دانش‌آموز مطابقت ندارد."})

    plan_requires_supporter = active_sub.plan_pricing.plan.has_supporter
    supporter = None
    if plan_requires_supporter:
        if not supporter_id:
            raise ValidationError({"supporter_id": "پلن این دانش‌آموز شامل پشتیبان است؛ انتخاب پشتیبان الزامی است."})
        supporter = User.objects.filter(id=supporter_id, role=UserRole.SUPPORTER, is_active=True).first()
        if not supporter:
            raise ValidationError({"supporter_id": "پشتیبان انتخاب شده معتبر نیست."})
    elif supporter_id:
        raise ValidationError({"supporter_id": "پلن این دانش‌آموز (متاپلن) شامل پشتیبان نیست."})

    student_profile.advisor = advisor
    student_profile.supporter = supporter
    student_profile.lifecycle_status = StudentLifecycleStatus.ACTIVE
    student_profile.save(update_fields=["advisor", "supporter", "lifecycle_status", "updated_at"])

    AssignmentLog.objects.create(
        student=student_profile,
        assigned_by=actor,
        advisor=advisor,
        supporter=supporter,
        note=note,
    )
    return student_profile