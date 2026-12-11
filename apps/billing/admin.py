from datetime import timedelta

from django.contrib import admin, messages
from django.db.models import QuerySet
from django.utils import timezone

from .models import Payment, Subscription, SubscriptionStatus


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("student", "plan_pricing", "status", "starts_at", "expires_at", "created_at")
    list_filter = ("status", "plan_pricing")
    search_fields = ("student__phone", "student__full_name")
    autocomplete_fields = ("student",)
    actions = ("activate_subscriptions",)

    def save_model(self, request, obj, form, change):
        now = timezone.now()
        if obj.status == SubscriptionStatus.ACTIVE:
            if not obj.starts_at:
                obj.starts_at = now
            if not obj.expires_at:
                months = getattr(obj.plan_pricing, "duration_months", 1) or 1
                obj.expires_at = obj.starts_at + timedelta(days=30 * months)
        super().save_model(request, obj, form, change)

    @admin.action(description="فعال‌سازی اشتراک‌های انتخاب‌شده (۳۰ روزه)")
    def activate_subscriptions(self, request, queryset: QuerySet):
        now = timezone.now()
        updated = 0
        for sub in queryset:
            months = getattr(sub.plan_pricing, "duration_months", 1) or 1
            sub.status = SubscriptionStatus.ACTIVE
            sub.starts_at = sub.starts_at or now
            sub.expires_at = now + timedelta(days=30 * months)
            sub.save(update_fields=["status", "starts_at", "expires_at", "updated_at"])
            updated += 1
        self.message_user(request, f"{updated} اشتراک فعال شد.", messages.SUCCESS)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("id", "subscription", "amount_toman", "gateway", "track_id", "status", "paid_at")
    list_filter = ("status", "gateway")
    search_fields = ("track_id", "ref_number", "subscription__student__phone", "subscription__student__full_name")
