import hashlib
import secrets

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from rest_framework.exceptions import PermissionDenied, Throttled, ValidationError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import StaffProfile, User, UserRole
from apps.core.sms import get_sms_provider
from apps.core.validators import validate_iranian_phone


def _otp_cache_key(phone: str) -> str:
    return f"auth:otp:{phone}"


def _otp_cooldown_key(phone: str) -> str:
    return f"auth:otp:cooldown:{phone}"


def _hash_otp(phone: str, code: str) -> str:
    return hashlib.sha256(f"{phone}:{code}:{settings.SECRET_KEY}".encode()).hexdigest()


def request_otp(*, phone: str) -> int:
    """
    Generates a 6-digit OTP, stores its hash in Redis with TTL, enforces cooldown,
    and sends via the configured SMS provider. Returns TTL in seconds.
    """
    validate_iranian_phone(phone)

    if cache.get(_otp_cooldown_key(phone)):
        raise Throttled(detail="لطفاً پیش از درخواست مجدد کد، یک دقیقه صبر کنید.")

    # Generate 6-digit cryptographic OTP
    code = f"{secrets.randbelow(900000) + 100000}"
    payload = {
        "hash": _hash_otp(phone, code),
        "attempts": 0,
    }

    cache.set(_otp_cache_key(phone), payload, timeout=settings.OTP_EXPIRY_SECONDS)
    cache.set(_otp_cooldown_key(phone), True, timeout=settings.OTP_RESEND_COOLDOWN_SECONDS)

    provider = get_sms_provider()
    sent = provider.send_otp(phone=phone, code=code)
    if sent is False:
        cache.delete(_otp_cache_key(phone))
        cache.delete(_otp_cooldown_key(phone))
        raise ValidationError({"detail": "ارسال پیامک کد تایید با خطا مواجه شد. لطفاً لحظاتی دیگر مجدداً تلاش کنید."})
    return settings.OTP_EXPIRY_SECONDS


@transaction.atomic
def verify_otp_and_login(*, phone: str, code: str) -> dict:
    """
    Verifies OTP from Redis, enforces max attempt limit (3),
    auto-registers students if new, and returns JWT tokens + role info.
    Staff cannot self-register; if a non-existent phone logs in, it becomes a STUDENT.
    """
    validate_iranian_phone(phone)
    key = _otp_cache_key(phone)
    payload = cache.get(key)

    if not payload:
        raise ValidationError({"code": "کد تایید منقضی شده یا نامعتبر است."})

    if payload["attempts"] >= settings.OTP_MAX_ATTEMPTS:
        cache.delete(key)
        raise ValidationError({"code": "تعداد تلاش‌های مجاز به پایان رسید. مجدداً درخواست کد دهید."})

    expected_hash = _hash_otp(phone, code)
    if not secrets.compare_digest(payload["hash"], expected_hash):
        payload["attempts"] += 1
        cache.set(key, payload, timeout=settings.OTP_EXPIRY_SECONDS)
        raise ValidationError({"code": "کد تایید اشتباه است."})

    # Consume OTP immediately so it cannot be replayed
    cache.delete(key)
    cache.delete(_otp_cooldown_key(phone))

    user, created = User.objects.get_or_create(
        phone=phone,
        defaults={"role": UserRole.STUDENT},
    )

    if not user.is_active:
        raise PermissionDenied("حساب کاربری شما غیرفعال شده است.")

    refresh = RefreshToken.for_user(user)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "user": user,
        "is_new_user": created,
    }


def login_with_password(*, phone: str, password: str) -> dict:
    validate_iranian_phone(phone)
    user = User.objects.filter(phone=phone, is_active=True).first()
    if not user or not user.check_password(password):
        raise ValidationError({"detail": "شماره موبایل یا رمز عبور اشتباه است."})

    refresh = RefreshToken.for_user(user)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "user": user,
    }


@transaction.atomic
def create_staff_member(
    *,
    creator: User,
    phone: str,
    full_name: str,
    role: str,
    specialty: str | None = None,
    password: str | None = None,
    max_capacity: int = 50,
    university_major: str = "",
    university_name: str = "",
    national_id: str = "",
) -> User:
    """
    Enforces RBAC hierarchy when creating staff accounts:
    - General Manager can create any staff role.
    - Head Advisor can only create Advisors within their own specialty.
    - Support Manager can only create Supporters.
    """
    if role == UserRole.STUDENT:
        raise ValidationError({"role": "ایجاد دانش‌آموز از طریق پنل همکاران مجاز نیست."})

    if creator.role == UserRole.HEAD_ADVISOR:
        creator_specialty = getattr(getattr(creator, "staff_profile", None), "specialty", None)
        if role != UserRole.ADVISOR or specialty != creator_specialty:
            raise PermissionDenied("سرمشاور فقط مجاز به تعریف مشاور در رشته تخصصی خود است.")
    elif creator.role == UserRole.SUPPORT_MANAGER:
        if role != UserRole.SUPPORTER:
            raise PermissionDenied("مدیر پشتیبانی فقط مجاز به تعریف پشتیبان است.")
    elif creator.role != UserRole.GENERAL_MANAGER:
        raise PermissionDenied("شما دسترسی لازم برای تعریف همکار را ندارید.")

    if role in {UserRole.ADVISOR, UserRole.HEAD_ADVISOR} and not specialty:
        raise ValidationError({"specialty": "تعیین رشته تخصصی برای مشاور و سرمشاور الزامی است."})

    if User.objects.filter(phone=phone).exists():
        raise ValidationError({"phone": "کاربری با این شماره موبایل قبلاً ثبت شده است."})

    user = User.objects.create_user(
        phone=phone,
        password=password,
        full_name=full_name,
        role=role,
        is_staff=(role == UserRole.GENERAL_MANAGER),
    )

    StaffProfile.objects.create(
        user=user,
        specialty=specialty,
        is_head_advisor=(role == UserRole.HEAD_ADVISOR),
        max_capacity=max_capacity,
        university_major=university_major,
        university_name=university_name,
        national_id=national_id,
    )
    return user


def _check_staff_manage_permission(editor: User, target: User) -> None:
    if editor.role == UserRole.GENERAL_MANAGER:
        return
    if editor.role == UserRole.SUPPORT_MANAGER:
        if target.role != UserRole.SUPPORTER:
            raise PermissionDenied("مدیر پشتیبانی فقط مجاز به مدیریت پشتیبانان است.")
        return
    if editor.role == UserRole.HEAD_ADVISOR:
        editor_spec = getattr(getattr(editor, "staff_profile", None), "specialty", None)
        target_spec = getattr(getattr(target, "staff_profile", None), "specialty", None)
        if target.role != UserRole.ADVISOR or target_spec != editor_spec:
            raise PermissionDenied("سرمشاور فقط مجاز به مدیریت مشاوران رشته تخصصی خود است.")
        return
    raise PermissionDenied("شما دسترسی لازم برای مدیریت همکاران را ندارید.")


@transaction.atomic
def update_staff_member(*, editor: User, target: User, **data) -> User:
    _check_staff_manage_permission(editor, target)

    user_changed = []
    if "full_name" in data:
        target.full_name = data["full_name"].strip()
        user_changed.append("full_name")

    if "phone" in data:
        new_phone = data["phone"].strip()
        validate_iranian_phone(new_phone)
        if User.objects.filter(phone=new_phone).exclude(id=target.id).exists():
            raise ValidationError({"phone": "این شماره موبایل قبلاً برای کاربر دیگری ثبت شده است."})
        target.phone = new_phone
        user_changed.append("phone")

    if user_changed:
        target.save(update_fields=user_changed)

    sp, _ = StaffProfile.objects.get_or_create(user=target)
    sp_fields = (
        "specialty",
        "university_major",
        "university_name",
        "national_id",
        "alocom_link",
        "bio",
        "max_capacity",
    )
    sp_changed = []
    for f in sp_fields:
        if f in data:
            setattr(sp, f, data[f])
            sp_changed.append(f)
    if sp_changed:
        sp.save(update_fields=sp_changed)

    target.refresh_from_db()
    return target


@transaction.atomic
def delete_staff_member(*, editor: User, target: User) -> None:
    _check_staff_manage_permission(editor, target)
    from apps.students.models import StudentProfile

    if target.role == UserRole.SUPPORTER:
        StudentProfile.objects.filter(supporter=target).update(supporter=None)
    elif target.role == UserRole.ADVISOR:
        StudentProfile.objects.filter(advisor=target).update(advisor=None)

    target.delete()