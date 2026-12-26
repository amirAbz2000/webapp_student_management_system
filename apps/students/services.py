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

@transaction.atomic
def create_student_by_staff(
    *,
    actor: User,
    full_name: str,
    phone: str,
    national_id: str = "",
    parent_phone: str = "",
    grade: str = "",
    specialty: str = "tajrobi",
    exam_type: str = "qalamchi",
    plan_code: str = "metaplus",
    duration_months: int = 1,
) -> StudentProfile:
    """
    Allows a Head Advisor (within their specialty) or General Manager to register
    an offline-enrolled student with an active subscription so staff can be assigned immediately.
    """
    from datetime import timedelta
    from django.core.exceptions import ValidationError as DjangoValidationError
    from django.utils import timezone
    from apps.billing.models import Subscription, SubscriptionStatus
    from apps.plans.models import Plan, PlanPricing

    if actor.role == UserRole.HEAD_ADVISOR:
        head_specialty = getattr(getattr(actor, "staff_profile", None), "specialty", None)
        if head_specialty and specialty != head_specialty:
            raise ValidationError({"specialty": "رشته دانش‌آموز باید با دپارتمان تخصصی شما مطابقت داشته باشد."})
    elif actor.role != UserRole.GENERAL_MANAGER:
        raise PermissionDenied("فقط مشاور ارشد یا مدیر کل مجاز به ثبت دانش‌آموز هستند.")

    try:
        validate_iranian_phone(phone)
    except DjangoValidationError as exc:
        raise ValidationError({"phone": exc.messages or ["شماره موبایل دانش‌آموز معتبر نیست."]}) from exc

    clean_parent_phone = (parent_phone or "").strip()
    if clean_parent_phone:
        try:
            validate_iranian_phone(clean_parent_phone)
        except DjangoValidationError as exc:
            raise ValidationError({"parent_phone": exc.messages or ["شماره تماس والدین معتبر نیست."]}) from exc

    clean_nid = (national_id or "").strip()
    if clean_nid:
        try:
            validate_iranian_national_id(clean_nid)
        except DjangoValidationError as exc:
            raise ValidationError({"national_id": exc.messages or ["کد ملی واردشده معتبر نیست."]}) from exc

    default_password = phone

    existing_user = User.objects.filter(phone=phone).first()
    if existing_user:
        if existing_user.role != UserRole.STUDENT:
            raise ValidationError({"phone": "این شماره موبایل قبلاً برای یک همکار ثبت شده است."})
        student_user = existing_user
        student_user.full_name = full_name.strip()
        student_user.is_active = True
        update_fields = ["full_name", "is_active", "updated_at"]
        if not student_user.has_usable_password():
            student_user.set_password(default_password)
            update_fields.append("password")
        student_user.save(update_fields=update_fields)
    else:
        student_user = User.objects.create_user(
            phone=phone,
            password=default_password,
            full_name=full_name.strip(),
            role=UserRole.STUDENT,
        )

    if clean_nid and StudentProfile.objects.filter(national_id=clean_nid).exclude(user=student_user).exists():
        raise ValidationError({"national_id": "این کد ملی قبلاً برای دانش‌آموز دیگری ثبت شده است."})

    profile, _ = StudentProfile.objects.get_or_create(user=student_user)
    profile.national_id = clean_nid or None
    profile.parent_phone = clean_parent_phone
    profile.grade = grade.strip()
    profile.specialty = specialty
    profile.exam_type = exam_type
    profile.is_profile_complete = True
    if not profile.advisor_id:
        profile.lifecycle_status = StudentLifecycleStatus.NEW
    profile.save()

    plan_defaults = {
        "metaplan": {"title": "طرح متاپلن", "has_supporter": False, "weekly_call_quota": 0, "price": 1500000},
        "metamentor": {"title": "طرح متامنتور", "has_supporter": True, "weekly_call_quota": 2, "price": 2500000},
        "metaplus": {"title": "طرح متاپلاس", "has_supporter": True, "weekly_call_quota": 4, "price": 3500000},
    }
    meta = plan_defaults.get(plan_code, plan_defaults["metaplus"])
    plan_obj, _ = Plan.objects.get_or_create(
        code=plan_code,
        defaults={
            "title": meta["title"],
            "has_supporter": meta["has_supporter"],
            "weekly_call_quota": meta["weekly_call_quota"],
        },
    )
    pricing_obj, _ = PlanPricing.objects.get_or_create(
        plan=plan_obj,
        duration_months=int(duration_months),
        defaults={"price_toman": meta["price"] * int(duration_months)},
    )

    now = timezone.now()
    Subscription.objects.filter(
        student=student_user,
        status=SubscriptionStatus.ACTIVE,
    ).update(status=SubscriptionStatus.CANCELLED)

    Subscription.objects.create(
        student=student_user,
        plan_pricing=pricing_obj,
        status=SubscriptionStatus.ACTIVE,
        starts_at=now,
        expires_at=now + timedelta(days=30 * int(duration_months)),
    )
    return profile
