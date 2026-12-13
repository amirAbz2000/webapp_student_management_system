from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import UserRole
from apps.accounts.permissions import IsHeadAdvisor, IsSupporter
from apps.students.selectors import get_visible_students
from apps.support.models import AdvisorEvaluation
from apps.support.selectors import (
    get_mood_donut_breakdown,
    get_visible_call_logs,
    get_weekly_call_quota_status,
)
from apps.support.serializers import (
    AdvisorEvaluationSerializer,
    CreateSupporterCallLogSerializer,
    StaffSupporterCallLogSerializer,
    StudentSupporterCallLogSerializer,
)
from apps.support.services import log_supporter_call, upsert_advisor_evaluation


class StudentCallLogListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Support"],
        responses={
            200: inline_serializer(
                name="StudentCallLogListResponse",
                fields={
                    "quota": inline_serializer(
                        name="WeeklyCallQuota",
                        fields={
                            "week_start": serializers.DateField(),
                            "week_end": serializers.DateField(),
                            "weekly_quota": serializers.IntegerField(),
                            "completed_calls": serializers.IntegerField(),
                            "remaining_calls": serializers.IntegerField(),
                        },
                    ),
                    "calls": StaffSupporterCallLogSerializer(many=True),
                },
            )
        },
    )
    def get(self, request, student_id: int):
        profile = get_object_or_404(get_visible_students(user=request.user), id=student_id)
        all_logs = get_visible_call_logs(user=request.user, student_profile=profile)
        total_logs = all_logs.count()
        logs = all_logs[max(0, total_logs - 20):]
        serializer_cls = (
            StudentSupporterCallLogSerializer
            if request.user.role == UserRole.STUDENT
            else StaffSupporterCallLogSerializer
        )
        quota = get_weekly_call_quota_status(
            student_profile=profile,
            reference_date=timezone.localdate(),
        )
        return Response(
            {
                "quota": quota,
                "calls": serializer_cls(logs, many=True).data,
            }
        )

    @extend_schema(
        tags=["Support"],
        request=CreateSupporterCallLogSerializer,
        responses={201: StaffSupporterCallLogSerializer},
    )
    def post(self, request, student_id: int):
        if not IsSupporter().has_permission(request, self):
            return Response({"detail": "فقط پشتیبان مجاز به ثبت تماس است."}, status=status.HTTP_403_FORBIDDEN)
        profile = get_object_or_404(get_visible_students(user=request.user), id=student_id)
        serializer = CreateSupporterCallLogSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        call_log = log_supporter_call(
            supporter=request.user,
            student_profile=profile,
            **serializer.validated_data,
        )
        return Response(StaffSupporterCallLogSerializer(call_log).data, status=status.HTTP_201_CREATED)


class MoodDonutReportView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Support"],
        responses={
            200: inline_serializer(
                name="MoodDonutResponse",
                fields={
                    "counts": serializers.DictField(child=serializers.IntegerField()),
                    "total_calls": serializers.IntegerField(),
                },
            )
        },
    )
    def get(self, request):
        if request.user.role == UserRole.STUDENT:
            return Response({"detail": "دسترسی مجاز نیست."}, status=status.HTTP_403_FORBIDDEN)
        return Response(get_mood_donut_breakdown(user=request.user))


class AdvisorEvaluationListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Support"], responses=AdvisorEvaluationSerializer(many=True))
    def get(self, request):
        qs = AdvisorEvaluation.objects.select_related("advisor", "head_advisor")
        if request.user.role == UserRole.GENERAL_MANAGER:
            pass
        elif request.user.role == UserRole.HEAD_ADVISOR:
            qs = qs.filter(head_advisor=request.user)
        elif request.user.role == UserRole.ADVISOR:
            qs = qs.filter(advisor=request.user)
        else:
            return Response({"detail": "دسترسی مجاز نیست."}, status=status.HTTP_403_FORBIDDEN)
        return Response(AdvisorEvaluationSerializer(qs, many=True).data)

    @extend_schema(
        tags=["Support"],
        request=AdvisorEvaluationSerializer,
        responses={201: AdvisorEvaluationSerializer},
    )
    def post(self, request):
        if not IsHeadAdvisor().has_permission(request, self):
            return Response({"detail": "فقط سرمشاور مجاز است."}, status=status.HTTP_403_FORBIDDEN)
        serializer = AdvisorEvaluationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        evaluation = upsert_advisor_evaluation(
            head_advisor=request.user,
            advisor_id=str(serializer.validated_data["advisor_id"]),
            month_key=serializer.validated_data["month_key"],
            score=serializer.validated_data["score"],
            evaluation_note=serializer.validated_data["evaluation_note"],
        )
        return Response(AdvisorEvaluationSerializer(evaluation).data, status=status.HTTP_201_CREATED)