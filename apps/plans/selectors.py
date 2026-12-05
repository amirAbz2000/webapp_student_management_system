from django.db.models import Prefetch, QuerySet

from apps.plans.models import Plan, PlanPricing


def get_active_plans_with_pricing() -> QuerySet[Plan]:
    """Prevents N+1 queries by prefetching only active pricings."""
    active_pricings = PlanPricing.objects.active().order_by("duration_months")
    return (
        Plan.objects.active()
        .prefetch_related(Prefetch("pricings", queryset=active_pricings))
        .order_by("sort_order", "id")
    )