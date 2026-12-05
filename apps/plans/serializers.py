# apps/plans/serializers.py
from rest_framework import serializers

from apps.plans.models import Plan, PlanPricing


class PlanPricingSerializer(serializers.ModelSerializer):
    discount_percent = serializers.IntegerField(read_only=True)

    class Meta:
        model = PlanPricing
        fields = ("id", "duration_months", "price_toman", "old_price_toman", "discount_percent")


class PlanSerializer(serializers.ModelSerializer):
    pricings = PlanPricingSerializer(many=True, read_only=True)

    class Meta:
        model = Plan
        fields = (
            "id",
            "code",
            "title",
            "description",
            "has_supporter",
            "weekly_call_quota",
            "weekly_advisor_sessions",
            "pricings",
        )