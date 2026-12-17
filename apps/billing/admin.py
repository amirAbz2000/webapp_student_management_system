from datetime import timedelta

from django.contrib import admin, messages
from django.db.models import QuerySet
from django.utils import timezone

from .models import Payment, Subscription, SubscriptionStatus


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("student", "plan_pricing", "status", "is_active", "starts_at", "expires_at", "created_at")
    list_filter = ("status", "is_active", "plan_pricing")
    search_fields = ("student__phone", "student__full_name")
    autocomplete_fields = ("student",)
    ordering = ("-created_at",)
    actions = ("activate_subscriptions", "cancel_subscriptions")

    def save_model(self, request, obj, form, change):
        now = timezone.now()
        if obj.status == SubscriptionStatus.ACTIVE:
            if not obj.starts_at:
                obj.starts_at = now
            if not obj.expires_at:
                months = getattr(obj.plan_pricing, "duration_months", 1) or 1
                obj.expires_at = obj.starts_at + timedelta(days=30 * months)
        super().save_model(request, obj, form, change)

    @admin.action(description="فعال‌سازی اشتراک‌های انتخاب‌شده")
    def activate_subscriptions(self, request, queryset: QuerySet):
        now = timezone.now()
        updated = 0
        for sub in queryset:
            months = getattr(sub.plan_pricing, "duration_months", 1) or 1
            sub.status = SubscriptionStatus.ACTIVE
            sub.is_active = True
            sub.starts_at = sub.starts_at or now
            sub.expires_at = now + timedelta(days=30 * months)
            sub.save(update_fields=["status", "is_active", "starts_at", "expires_at", "updated_at"])
            updated += 1
        self.message_user(request, f"{updated} اشتراک فعال شد.", messages.SUCCESS)

    @admin.action(description="لغو و غیرفعال‌سازی اشتراک‌های انتخاب‌شده")
    def cancel_subscriptions(self, request, queryset: QuerySet):
        updated = queryset.update(
            status=SubscriptionStatus.CANCELLED,
            is_active=False,
            updated_at=timezone.now(),
        )
        self.message_user(request, f"{updated} اشتراک لغو و غیرفعال شد.", messages.WARNING)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("created_at", "paid_at", "status", "track_id", "amount_toman", "gateway", "subscription", "is_active", "id")
    list_filter = ("status", "gateway", "is_active")
    search_fields = ("track_id", "ref_number", "subscription__student__phone", "subscription__student__full_name")
    ordering = ("-created_at",)
