import uuid

from django.conf import settings
from django.db import models

from apps.core.models import SoftDeleteModel, TimeStampedModel
from apps.plans.models import PlanPricing


class SubscriptionStatus(models.TextChoices):
    PENDING = "pending", "در انتظار پرداخت"
    ACTIVE = "active", "فعال"
    EXPIRED = "expired", "منقضی شده"
    CANCELLED = "cancelled", "لغو شده"


class PaymentStatus(models.TextChoices):
    PENDING = "pending", "در انتظار پرداخت"
    PAID = "paid", "پرداخت شده (تایید نشده)"
    VERIFIED = "verified", "تایید شده"
    FAILED = "failed", "ناموفق"


class Subscription(TimeStampedModel, SoftDeleteModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="subscriptions",
    )
    plan_pricing = models.ForeignKey(
        PlanPricing,
        on_delete=models.PROTECT,
        related_name="subscriptions",
    )
    status = models.CharField(
        max_length=20,
        choices=SubscriptionStatus.choices,
        default=SubscriptionStatus.PENDING,
        db_index=True,
    )
    starts_at = models.DateTimeField(null=True, blank=True, db_index=True)
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        db_table = "billing_subscription"
        indexes = [
            models.Index(fields=["student", "status", "expires_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.student.phone} - {self.plan_pricing} ({self.status})"


class Payment(TimeStampedModel, SoftDeleteModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    subscription = models.ForeignKey(
        Subscription,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    amount_toman = models.BigIntegerField()
    gateway = models.CharField(max_length=30, default="zibal")
    track_id = models.CharField(max_length=100, unique=True, null=True, blank=True, db_index=True)
    ref_number = models.CharField(max_length=100, blank=True)
    status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.PENDING,
        db_index=True,
    )
    paid_at = models.DateTimeField(null=True, blank=True)
    raw_callback_data = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "billing_payment"
        indexes = [
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"Payment {self.track_id or self.id} ({self.status})"