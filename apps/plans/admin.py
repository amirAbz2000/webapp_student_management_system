from django.contrib import admin

from apps.plans.models import Plan, PlanPricing


class PlanPricingInline(admin.TabularInline):
    model = PlanPricing
    extra = 0
    fields = ("duration_months", "price_toman", "old_price_toman", "is_active")


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ("title", "code", "has_supporter", "weekly_call_quota", "weekly_advisor_sessions", "sort_order", "is_active")
    list_editable = ("sort_order", "is_active")
    search_fields = ("title", "code")
    inlines = [PlanPricingInline]


@admin.register(PlanPricing)
class PlanPricingAdmin(admin.ModelAdmin):
    list_display = ("plan", "duration_months", "price_toman", "old_price_toman", "discount_percent", "is_active")
    list_filter = ("plan", "duration_months", "is_active")
    list_editable = ("price_toman", "old_price_toman", "is_active")
    ordering = ("plan__sort_order", "duration_months")
