from datetime import timedelta
from unittest.mock import patch

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.billing.models import Subscription, SubscriptionStatus
from apps.billing.selectors import has_active_subscription
from apps.billing.tasks import expire_overdue_subscriptions_task
from apps.plans.models import Plan, PlanPricing


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def student():
    return User.objects.create_user(phone="09125556677", role=UserRole.STUDENT)


@pytest.fixture
def metaplus_3m():
    plan = Plan.objects.create(
        code="metaplus",
        title="متاپلاس",
        has_supporter=True,
        weekly_call_quota=4,
        weekly_advisor_sessions=2,
    )
    return PlanPricing.objects.create(
        plan=plan,
        duration_months=3,
        price_toman=3_000_000,
        old_price_toman=3_600_000,
    )


@pytest.mark.django_db
class TestZibalPaymentAndSubscription:
    @patch("apps.billing.services.zibal_client.verify_payment")
    @patch("apps.billing.services.zibal_client.request_payment")
    def test_full_zibal_flow_and_idempotency(
        self, mock_request, mock_verify, api_client, student, metaplus_3m
    ):
        mock_request.return_value = {
            "track_id": "99887766",
            "payment_url": "https://gateway.zibal.ir/start/99887766",
        }
        mock_verify.return_value = {
            "result": 100,
            "amount": 3_000_000 * 10,  # Rials
            "refNumber": "REF123456",
        }

        # 1. Student initiates checkout
        api_client.force_authenticate(user=student)
        checkout_res = api_client.post(
            reverse("billing-checkout"),
            {"plan_pricing_id": metaplus_3m.id},
        )
        assert checkout_res.status_code == status.HTTP_201_CREATED
        assert checkout_res.data["track_id"] == "99887766"
        assert has_active_subscription(student=student) is False

        # 2. Zibal callback verifies payment and activates subscription
        callback_url = reverse("billing-zibal-callback")
        cb_res = api_client.get(callback_url, {"trackId": "99887766", "success": "1"})
        assert cb_res.status_code == status.HTTP_200_OK
        assert cb_res.data["verified"] is True
        assert cb_res.data["already_verified"] is False
        assert has_active_subscription(student=student) is True

        # 3. Duplicate callback (idempotency check) does NOT call Zibal verify again
        cb_res_2 = api_client.get(callback_url, {"trackId": "99887766", "success": "1"})
        assert cb_res_2.status_code == status.HTTP_200_OK
        assert cb_res_2.data["already_verified"] is True
        assert mock_verify.call_count == 1

    def test_expire_overdue_subscriptions_celery_task(self, student, metaplus_3m):
        past = timezone.now() - timedelta(days=1)
        sub = Subscription.objects.create(
            student=student,
            plan_pricing=metaplus_3m,
            status=SubscriptionStatus.ACTIVE,
            starts_at=past - timedelta(days=90),
            expires_at=past,
        )

        expired_count = expire_overdue_subscriptions_task()
        assert expired_count == 1

        sub.refresh_from_db()
        assert sub.status == SubscriptionStatus.EXPIRED
        assert has_active_subscription(student=student) is False