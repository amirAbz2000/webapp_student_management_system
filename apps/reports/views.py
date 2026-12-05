# apps/reports/views.py
import datetime
import jdatetime
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import (
    IsAdvisor,
    IsGeneralManager,
    IsHeadAdvisor,
    IsSupporter,
    IsSupportManager,
)
from apps.core.fields import JalaliDateField
from apps.reports.cache import get_or_set_report_cache
from apps.reports.selectors import (
    get_advisor_workload_report,
    get_monthly_executive_rollup,
    get_student_progress_report,
    get_supporter_calls_report,
)
from apps.reports.serializers import (
    AdvisorWorkloadItemSerializer,
    MonthlyRollupSerializer,
    StudentProgressReportSerializer,
    SupporterCallsReportItemSerializer,
)
from apps.students.selectors import get_visible_students


def _parse_date_range(request, default_days: int = 30) -> tuple[datetime.date, datetime.date]:
    field = JalaliDateField()
    end_raw = request.query_params.get("end_date")
    start_raw = request.query_params.get("start_date")

    end_date = field.to_internal_value(end_raw) if end_raw else timezone.localdate()
    start_date = (
        field.to_internal_value(start_raw)
        if start_raw
        else end_date - datetime.timedelta(days=default_days)
    )
    return start_date, end_date


class StudentProgressReportView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Reports"],
        parameters=[
            OpenApiParameter("start_date", str, description="Jalali start date (e.g. 1405/08/01)"),
            OpenApiParameter("end_date", str, description="Jalali end date (e.g. 1405/09/01)"),
        ],
        responses=StudentProgressReportSerializer,
    )
    def get(self, request, student_id: int):
        profile = get_object_or_404(get_visible_students(user=request.user), id=student_id)
        start_date, end_date = _parse_date_range(request, default_days=30)

        cache_key = f"report:student_progress:{profile.id}:{start_date}:{end_date}"
        data = get_or_set_report_cache(
            cache_key=cache_key,
            builder=lambda: get_student_progress_report(
                student_profile=profile, start_date=start_date, end_date=end_date
            ),
        )
        return Response(StudentProgressReportSerializer(data).data)


class AdvisorWorkloadReportView(APIView):
    permission_classes = [IsGeneralManager | IsHeadAdvisor | IsAdvisor]

    @extend_schema(tags=["Reports"], responses=AdvisorWorkloadItemSerializer(many=True))
    def get(self, request):
        scope = getattr(getattr(request.user, "staff_profile", None), "specialty", "all")
        cache_key = f"report:advisor_workload:{request.user.role}:{scope}:{request.user.id}"
        data = get_or_set_report_cache(
            cache_key=cache_key,
            builder=lambda: get_advisor_workload_report(user=request.user),
        )
        return Response(AdvisorWorkloadItemSerializer(data, many=True).data)


class SupporterCallsReportView(APIView):
    permission_classes = [IsGeneralManager | IsSupportManager | IsSupporter]

    @extend_schema(
        tags=["Reports"],
        parameters=[
            OpenApiParameter("start_date", str, description="Jalali start date"),
            OpenApiParameter("end_date", str, description="Jalali end date"),
        ],
        responses=SupporterCallsReportItemSerializer(many=True),
    )
    def get(self, request):
        start_date, end_date = _parse_date_range(request, default_days=30)
        cache_key = f"report:supporter_calls:{request.user.role}:{request.user.id}:{start_date}:{end_date}"
        data = get_or_set_report_cache(
            cache_key=cache_key,
            builder=lambda: get_supporter_calls_report(
                user=request.user, start_date=start_date, end_date=end_date
            ),
        )
        return Response(SupporterCallsReportItemSerializer(data, many=True).data)


class MonthlyRollupReportView(APIView):
    permission_classes = [IsGeneralManager]

    @extend_schema(
        tags=["Reports"],
        parameters=[
            OpenApiParameter("jalali_year", int, description="e.g. 1405"),
            OpenApiParameter("jalali_month", int, description="1..12"),
        ],
        responses=MonthlyRollupSerializer,
    )
    def get(self, request):
        today_j = jdatetime.date.today()
        j_year = int(request.query_params.get("jalali_year", today_j.year))
        j_month = int(request.query_params.get("jalali_month", today_j.month))

        cache_key = f"report:monthly_rollup:{j_year}:{j_month}"
        data = get_or_set_report_cache(
            cache_key=cache_key,
            builder=lambda: get_monthly_executive_rollup(jalali_year=j_year, jalali_month=j_month),
            timeout=600,  # 10 minutes
        )
        return Response(MonthlyRollupSerializer(data).data)