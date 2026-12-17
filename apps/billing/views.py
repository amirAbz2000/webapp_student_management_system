from urllib.parse import urlencode

from django.conf import settings
from django.http import HttpResponseRedirect
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework.exceptions import ValidationError
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsStudent
from apps.billing.selectors import get_active_subscription
from apps.billing.serializers import CheckoutSerializer, SubscriptionSerializer
from apps.billing.services import initiate_subscription_payment, verify_zibal_callback


class CheckoutView(APIView):
    permission_classes = [IsStudent]

    @extend_schema(
        tags=["Billing"],
        request=CheckoutSerializer,
        responses={
            201: inline_serializer(
                name="CheckoutResponse",
                fields={
                    "payment_id": serializers.UUIDField(),
                    "track_id": serializers.CharField(),
                    "payment_url": serializers.URLField(),
                },
            )
        },
    )
    def post(self, request):
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = initiate_subscription_payment(
            student=request.user,
            plan_pricing_id=serializer.validated_data["plan_pricing_id"],
        )
        return Response(result, status=status.HTTP_201_CREATED)


class ZibalCallbackView(APIView):
    """
    Zibal redirects the user's browser here via GET:
    /api/v1/billing/callback/?success=1&status=2&trackId=12345&orderId=...
    """

    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Billing"],
        parameters=[
            OpenApiParameter("trackId", str, required=True, description="Zibal trackId"),
            OpenApiParameter("success", str, required=True, description="1 for success, 0 for failed"),
        ],
        responses={
            200: inline_serializer(
                name="ZibalCallbackResponse",
                fields={
                    "verified": serializers.BooleanField(),
                    "already_verified": serializers.BooleanField(),
                    "subscription_id": serializers.UUIDField(required=False),
                    "ref_number": serializers.CharField(required=False),
                    "expires_at": serializers.DateTimeField(required=False),
                    "detail": serializers.CharField(required=False),
                },
            )
        },
    )
    def get(self, request):
        track_id = request.query_params.get("trackId", "")
        success_flag = request.query_params.get("success", "0")
        wants_html = (
            "text/html" in request.headers.get("Accept", "")
            or request.query_params.get("redirect") == "1"
        )
        frontend_url = getattr(settings, "FRONTEND_STUDENT_URL", "").strip()
        sep = "&" if "?" in frontend_url else "?"

        try:
            result = verify_zibal_callback(
                track_id=track_id,
                success_flag=success_flag,
                callback_params=dict(request.query_params),
            )
        except ValidationError:
            if wants_html and frontend_url:
                params = urlencode({"payment": "failed", "msg": "تراکنش یافت نشد."})
                return HttpResponseRedirect(f"{frontend_url}{sep}{params}")
            raise

        if wants_html and frontend_url:
            if result["verified"]:
                params = urlencode({
                    "payment": "success",
                    "ref": result.get("ref_number", ""),
                    "already": "1" if result.get("already_verified") else "0",
                })
            else:
                params = urlencode({
                    "payment": "failed",
                    "msg": result.get("detail", "پرداخت ناموفق بود."),
                })
            return HttpResponseRedirect(f"{frontend_url}{sep}{params}")

        http_status = status.HTTP_200_OK if result["verified"] else status.HTTP_400_BAD_REQUEST
        return Response(result, status=http_status)


class MySubscriptionView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Billing"],
        responses={
            200: inline_serializer(
                name="MySubscriptionResponse",
                fields={
                    "active": serializers.BooleanField(),
                    "subscription": SubscriptionSerializer(allow_null=True),
                },
            )
        },
    )
    def get(self, request):
        sub = get_active_subscription(student=request.user)
        if not sub:
            return Response({"active": False, "subscription": None})
        return Response({"active": True, "subscription": SubscriptionSerializer(sub).data})