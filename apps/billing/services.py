from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User, UserRole
from apps.billing.models import (
    Payment,
    PaymentStatus,
    Subscription,
    SubscriptionStatus,
)
from apps.billing.selectors import get_active_subscription
from apps.billing.zibal import zibal_client
from apps.plans.models import PlanPricing


def _ensure_student_profile_complete(student: User) -> None:
    """
    Students must complete their profile (name, national ID, parent phone, grade, major, exam type)
    before purchasing a plan. Connected to StudentProfile in Phase 4.
    """
    profile = getattr(student, "student_profile", None)
    if profile is not None and not profile.is_profile_complete:
        raise ValidationError(
            {"detail": "پیش از خرید اشتراک، ابتدا پروفایل دانش‌آموزی خود را تکمیل کنید."}
        )


@transaction.atomic
def initiate_subscription_payment(*, student: User, plan_pricing_id: int) -> dict:
    if student.role != UserRole.STUDENT:
        raise ValidationError({"detail": "فقط دانش‌آموزان مجاز به خرید اشتراک هستند."})

    _ensure_student_profile_complete(student)

    pricing = (
        PlanPricing.objects.active()
        .select_related("plan")
        .filter(id=plan_pricing_id, plan__is_active=True)
        .first()
    )
    if not pricing:
        raise ValidationError({"plan_pricing_id": "پلن انتخاب شده معتبر نیست."})

    subscription = Subscription.objects.create(
        student=student,
        plan_pricing=pricing,
        status=SubscriptionStatus.PENDING,
    )
    payment = Payment.objects.create(
        subscription=subscription,
        amount_toman=pricing.price_toman,
        status=PaymentStatus.PENDING,
    )

    zibal_res = zibal_client.request_payment(
        amount_toman=pricing.price_toman,
        order_id=str(payment.id),
        mobile=student.phone,
        description=f"اشتراک {pricing.plan.title} ({pricing.duration_months} ماهه)",
    )

    payment.track_id = zibal_res["track_id"]
    payment.save(update_fields=["track_id", "updated_at"])

    return {
        "payment_id": str(payment.id),
        "track_id": payment.track_id,
        "payment_url": zibal_res["payment_url"],
    }


@transaction.atomic
def verify_zibal_callback(*, track_id: str, success_flag: str, callback_params: dict) -> dict:
    """
    Idempotent server-side verification.
    Uses SELECT FOR UPDATE to prevent race conditions on duplicate callbacks.
    """
    payment = (
        Payment.objects.select_for_update()
        .select_related("subscription__plan_pricing__plan", "subscription__student")
        .filter(track_id=track_id)
        .first()
    )
    if not payment:
        raise ValidationError({"track_id": "تراکنش یافت نشد."})

    # Idempotency guard: already verified
    if payment.status == PaymentStatus.VERIFIED:
        return {
            "verified": True,
            "already_verified": True,
            "subscription_id": str(payment.subscription_id),
            "ref_number": payment.ref_number,
        }

    payment.raw_callback_data = callback_params

    if str(success_flag) != "1":
        payment.status = PaymentStatus.FAILED
        payment.save(update_fields=["status", "raw_callback_data", "updated_at"])
        return {
            "verified": False,
            "already_verified": False,
            "detail": "پرداخت توسط کاربر لغو یا ناموفق شد."}

    verify_res = zibal_client.verify_payment(track_id=track_id)
    result_code = verify_res.get("result")

    # Zibal result 100 = newly verified, 201 = already verified on Zibal side
    if result_code not in (100, 201):
        payment.status = PaymentStatus.FAILED
        payment.save(update_fields=["status", "raw_callback_data", "updated_at"])
        return {
            "verified": False,
            "already_verified": False,
            "detail": verify_res.get("message", "تایید پرداخت ناموفق بود.")}

    # Verify paid amount matches our DB record (in Rials)
    expected_rials = payment.amount_toman * 10
    if verify_res.get("amount") != expected_rials:
        payment.status = PaymentStatus.FAILED
        payment.save(update_fields=["status", "raw_callback_data", "updated_at"])
        return {
            "verified": False,
            "already_verified": False,
            "detail": "مبلغ پرداختی با مبلغ فاکتور مطابقت ندارد."}

    now = timezone.now()
    payment.status = PaymentStatus.VERIFIED
    payment.ref_number = str(verify_res.get("refNumber", ""))
    payment.paid_at = now
    payment.save(
        update_fields=["status",
                       "ref_number",
                       "paid_at",
                       "raw_callback_data",
                       "updated_at"])

    # Activate subscription (stacking duration if renewing an active subscription)
    subscription = payment.subscription
    existing_active = get_active_subscription(student=subscription.student)
    start_time = existing_active.expires_at if existing_active else now
    duration_days = subscription.plan_pricing.duration_months * 30

    subscription.status = SubscriptionStatus.ACTIVE
    subscription.starts_at = start_time
    subscription.expires_at = start_time + timedelta(days=duration_days)
    subscription.save(update_fields=[
        "status",
        "starts_at",
        "expires_at",
        "updated_at"])

    return {
        "verified": True,
        "already_verified": False,
        "subscription_id": str(subscription.id),
        "ref_number": payment.ref_number,
        "expires_at": subscription.expires_at,
    }


def expire_overdue_subscriptions() -> int:
    """
    Marks all active subscriptions whose expires_at has passed as EXPIRED.
    Called periodically by Celery Beat.
    """
    now = timezone.now()
    updated_count = Subscription.objects.filter(
        status=SubscriptionStatus.ACTIVE,
        expires_at__lte=now,
    ).update(status=SubscriptionStatus.EXPIRED, updated_at=now)
    return updated_count