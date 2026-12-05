# apps/billing/serializers.py
from rest_framework import serializers

from apps.billing.models import Subscription


class CheckoutSerializer(serializers.Serializer):
    plan_pricing_id = serializers.IntegerField(min_value=1)


class SubscriptionSerializer(serializers.ModelSerializer):
    plan_code = serializers.CharField(source="plan_pricing.plan.code", read_only=True)
    plan_title = serializers.CharField(source="plan_pricing.plan.title", read_only=True)
    duration_months = serializers.IntegerField(
        source="plan_pricing.duration_months", read_only=True)

    class Meta:
        model = Subscription
        fields = (
            "id",
            "plan_code",
            "plan_title",
            "duration_months",
            "status",
            "starts_at",
            "expires_at",
        )