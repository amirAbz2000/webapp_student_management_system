import datetime
from zoneinfo import ZoneInfo
import jdatetime
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsGeneralManager, IsSupporter, IsSupportManager
from apps.announcements.selectors import (
    get_supporter_monthly_announcement_report,
    get_visible_call_tasks,
)
from apps.announcements.serializers import (
    CallTaskSerializer,
    CompleteCallTaskSerializer,
    ExcelBatchUploadSerializer,
    SingleCallTaskCreateSerializer,
)
from apps.announcements.services import (
    claim_call_task,
    complete_call_task,
    create_call_tasks_from_excel,
    create_single_call_task,
)

TEHRAN_TZ = ZoneInfo("Asia/Tehran")


class CallTaskListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Announcements"],
        parameters=[
            OpenApiParameter("status", str, description="open | mine | done"),
        ],
        responses=CallTaskSerializer(many=True),
    )
    def get(self, request):
        status_filter = request.query_params.get("status")
        qs = get_visible_call_tasks(user=request.user, status_filter=status_filter)
        return Response(CallTaskSerializer(qs, many=True).data)

    @extend_schema(
        tags=["Announcements"],
        request=SingleCallTaskCreateSerializer,
        responses={201: CallTaskSerializer},
    )
    def post(self, request):
        serializer = SingleCallTaskCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        task = create_single_call_task(manager=request.user, **serializer.validated_data)
        return Response(CallTaskSerializer(task).data, status=status.HTTP_201_CREATED)


class ExcelAnnouncementUploadView(APIView):
    permission_classes = [IsSupportManager | IsGeneralManager]
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(
        tags=["Announcements"],
        request={"multipart/form-data": ExcelBatchUploadSerializer},
        responses={
            201: inline_serializer(
                name="ExcelBatchUploadResponse",
                fields={
                    "batch_id": serializers.IntegerField(),
                    "created_count": serializers.IntegerField(),
                    "skipped_count": serializers.IntegerField(),
                },
            )
        },
    )
    def post(self, request):
        serializer = ExcelBatchUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        result = create_call_tasks_from_excel(
            manager=request.user,
            title=data["title"],
            description=data["description"],
            excel_file=data["file"],
            suggested_minutes=data["suggested_minutes"],
            suggested_price_toman=data["suggested_price_toman"],
        )
        return Response(result, status=status.HTTP_201_CREATED)


class ClaimCallTaskView(APIView):
    permission_classes = [IsSupporter]

    @extend_schema(
        tags=["Announcements"],
        request=None,
        responses=CallTaskSerializer,
    )
    def post(self, request, task_id: int):
        task = claim_call_task(supporter=request.user, task_id=task_id)
        return Response(CallTaskSerializer(task).data, status=status.HTTP_200_OK)


class CompleteCallTaskView(APIView):
    permission_classes = [IsSupporter]

    @extend_schema(
        tags=["Announcements"],
        request=CompleteCallTaskSerializer,
        responses=CallTaskSerializer,
    )
    def post(self, request, task_id: int):
        serializer = CompleteCallTaskSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        task = complete_call_task(
            supporter=request.user,
            task_id=task_id,
            **serializer.validated_data,
        )
        return Response(CallTaskSerializer(task).data, status=status.HTTP_200_OK)


class SupporterMonthlyCallReportView(APIView):
    permission_classes = [IsSupportManager | IsGeneralManager]

    @extend_schema(
        tags=["Announcements"],
        parameters=[
            OpenApiParameter("jalali_year", int, description="e.g. 1405"),
            OpenApiParameter("jalali_month", int, description="1..12"),
        ],
        responses={
            200: inline_serializer(
                name="SupporterMonthlyCallReportResponse",
                fields={
                    "jalali_year": serializers.IntegerField(),
                    "jalali_month": serializers.IntegerField(),
                    "supporters": serializers.ListField(child=serializers.DictField()),
                },
            )
        },
    )
    def get(self, request):
        now_j = jdatetime.date.today()
        j_year = int(request.query_params.get("jalali_year", now_j.year))
        j_month = int(request.query_params.get("jalali_month", now_j.month))

        start_g = jdatetime.date(j_year, j_month, 1).togregorian()
        next_y, next_m = (j_year + 1, 1) if j_month == 12 else (j_year, j_month + 1)
        end_g = jdatetime.date(next_y, next_m, 1).togregorian()

        start_dt = datetime.datetime.combine(start_g, datetime.time.min, tzinfo=TEHRAN_TZ)
        end_dt = datetime.datetime.combine(end_g, datetime.time.min, tzinfo=TEHRAN_TZ)

        rows = get_supporter_monthly_announcement_report(start_dt=start_dt, end_dt=end_dt)
        return Response({"jalali_year": j_year, "jalali_month": j_month, "supporters": rows})