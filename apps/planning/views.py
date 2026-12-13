from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdvisor, IsStudent
from apps.billing.permissions import HasActiveSubscription
from apps.planning.models import AdvisorSession, DailyFeedback, StudyTask
from apps.planning.selectors import get_tasks_for_student
from apps.planning.serializers import (
    AdvisorSessionSerializer,
    DailyFeedbackSerializer,
    StudyReportSerializer,
    StudyTaskSerializer,
    TaraazScoreSerializer,
)
from apps.planning.services import (
    create_study_task,
    log_advisor_session,
    record_taraaz_score,
    submit_study_report,
    upsert_daily_feedback,
)
from apps.students.selectors import get_visible_students


class StudentTaskListCreateView(APIView):
    permission_classes = [IsAuthenticated, HasActiveSubscription]

    @extend_schema(tags=["Planning"], responses=StudyTaskSerializer(many=True))
    def get(self, request, student_id: int):
        profile = get_object_or_404(get_visible_students(user=request.user), id=student_id)
        tasks = get_tasks_for_student(student_profile=profile)
        return Response(StudyTaskSerializer(tasks, many=True).data)

    @extend_schema(
        tags=["Planning"],
        request=StudyTaskSerializer,
        responses={201: StudyTaskSerializer},
    )
    def post(self, request, student_id: int):
        if not IsAdvisor().has_permission(request, self):
            return Response(
                {"detail": "فقط مشاور مجاز به ثبت برنامه است."},
                status=status.HTTP_403_FORBIDDEN,
            )
        profile = get_object_or_404(get_visible_students(user=request.user), id=student_id)
        serializer = StudyTaskSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        task = create_study_task(
            advisor=request.user,
            student_profile=profile,
            **serializer.validated_data,
        )
        return Response(StudyTaskSerializer(task).data, status=status.HTTP_201_CREATED)


class StudyTaskDeleteView(APIView):
    permission_classes = [IsAdvisor]

    @extend_schema(tags=["Planning"], request=None, responses={204: None})
    def delete(self, request, task_id: int):
        task = get_object_or_404(
            StudyTask.objects.select_related("student"),
            id=task_id,
            student__advisor=request.user,
        )
        task.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class SubmitStudyReportView(APIView):
    permission_classes = [IsStudent, HasActiveSubscription]

    @extend_schema(
        tags=["Planning"],
        request=StudyReportSerializer,
        responses=StudyReportSerializer,
    )
    def post(self, request, task_id: int):
        task = get_object_or_404(StudyTask.objects.select_related("student"), id=task_id)
        serializer = StudyReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        report = submit_study_report(
            student_user=request.user,
            task=task,
            **serializer.validated_data,
        )
        return Response(StudyReportSerializer(report).data, status=status.HTTP_200_OK)


class AdvisorSessionCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Planning"], responses=AdvisorSessionSerializer(many=True))
    def get(self, request, student_id: int):
        profile = get_object_or_404(get_visible_students(user=request.user), id=student_id)
        sessions = AdvisorSession.objects.filter(student=profile).order_by("session_date", "id")
        return Response(AdvisorSessionSerializer(sessions, many=True).data)

    @extend_schema(
        tags=["Planning"],
        request=AdvisorSessionSerializer,
        responses={201: AdvisorSessionSerializer},
    )
    def post(self, request, student_id: int):
        if not IsAdvisor().has_permission(request, self):
            return Response(
                {"detail": "فقط مشاور مجاز به ثبت جلسه است."},
                status=status.HTTP_403_FORBIDDEN,
            )
        profile = get_object_or_404(get_visible_students(user=request.user), id=student_id)
        serializer = AdvisorSessionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session = log_advisor_session(
            advisor=request.user,
            student_profile=profile,
            **serializer.validated_data,
        )
        return Response(AdvisorSessionSerializer(session).data, status=status.HTTP_201_CREATED)


class AdvisorSessionDeleteView(APIView):
    permission_classes = [IsAdvisor]

    @extend_schema(tags=["Planning"], responses={204: None})
    def delete(self, request, session_id: int):
        session = get_object_or_404(
            AdvisorSession.objects.select_related("student"),
            id=session_id,
            student__in=get_visible_students(user=request.user),
        )
        session.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class DailyFeedbackView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Planning"], responses=DailyFeedbackSerializer(many=True))
    def get(self, request, student_id: int):
        profile = get_object_or_404(get_visible_students(user=request.user), id=student_id)
        feedbacks = (
            DailyFeedback.objects.filter(student=profile)
            .select_related("advisor")
            .order_by("-target_date")
        )
        return Response(DailyFeedbackSerializer(feedbacks, many=True).data)

    @extend_schema(
        tags=["Planning"],
        request=DailyFeedbackSerializer,
        responses=DailyFeedbackSerializer,
    )
    def post(self, request, student_id: int):
        if not IsAdvisor().has_permission(request, self):
            return Response(
                {"detail": "فقط مشاور مجاز به ثبت بازخورد است."},
                status=status.HTTP_403_FORBIDDEN,
            )
        profile = get_object_or_404(get_visible_students(user=request.user), id=student_id)
        serializer = DailyFeedbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        feedback = upsert_daily_feedback(
            advisor=request.user,
            student_profile=profile,
            **serializer.validated_data,
        )
        return Response(DailyFeedbackSerializer(feedback).data, status=status.HTTP_200_OK)


class TaraazScoreCreateView(APIView):
    permission_classes = [IsAdvisor]

    @extend_schema(
        tags=["Planning"],
        request=TaraazScoreSerializer,
        responses={201: TaraazScoreSerializer},
    )
    def post(self, request, student_id: int):
        profile = get_object_or_404(get_visible_students(user=request.user), id=student_id)
        serializer = TaraazScoreSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        taraaz = record_taraaz_score(
            advisor=request.user,
            student_profile=profile,
            **serializer.validated_data,
        )
        return Response(TaraazScoreSerializer(taraaz).data, status=status.HTTP_201_CREATED)