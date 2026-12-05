from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.plans.selectors import get_active_plans_with_pricing
from apps.plans.serializers import PlanSerializer


class PlanListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(tags=["Plans"], responses=PlanSerializer(many=True))
    def get(self, request):
        plans = get_active_plans_with_pricing()
        return Response(PlanSerializer(plans, many=True).data)