from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsGeneralManager, IsHeadAdvisor, IsStudent
from apps.students.selectors import get_visible_students
from apps.students.serializers import (
    AssignStaffSerializer,
    CompleteProfileSerializer,
    StudentProfileSerializer,
CreateStudentByStaffSerializer ,
)
from apps.students.services import assign_staff_to_student, complete_student_profile


class CompleteProfileView(APIView):
    permission_classes = [IsStudent]

    @extend_schema(
        tags=["Students"],
        request=CompleteProfileSerializer,
        responses=StudentProfileSerializer,
    )
    def post(self, request):
        serializer = CompleteProfileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = complete_student_profile(student_user=request.user, **serializer.validated_data)
        return Response(StudentProfileSerializer(profile).data, status=status.HTTP_200_OK)


class StudentListView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Students"],
        parameters=[
            OpenApiParameter("lifecycle_status", str, description="Filter by new | active | inactive"),
        ],
        responses=StudentProfileSerializer(many=True),
    )
    def get(self, request):
        qs = get_visible_students(user=request.user)
        status_filter = request.query_params.get("lifecycle_status")
        if status_filter:
            qs = qs.filter(lifecycle_status=status_filter)
        return Response(StudentProfileSerializer(qs, many=True).data)


class AssignStaffView(APIView):
    permission_classes = [IsHeadAdvisor | IsGeneralManager]

    @extend_schema(
        tags=["Students"],
        request=AssignStaffSerializer,
        responses=StudentProfileSerializer,
    )
    def post(self, request, student_id: int):
        profile = get_object_or_404(get_visible_students(user=request.user), id=student_id)
        serializer = AssignStaffSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = assign_staff_to_student(
            actor=request.user,
            student_profile=profile,
            **serializer.validated_data,
        )
        return Response(StudentProfileSerializer(updated).data, status=status.HTTP_200_OK)

from django.shortcuts import get_object_or_404
from rest_framework import status as drf_status
from rest_framework.permissions import IsAuthenticated as DRFIsAuthenticated
from apps.students.serializers import NextSessionUpdateSerializer, StudentProfileSerializer as _StudentProfileSerializer
from apps.students.selectors import get_visible_students as _get_visible_students


class UpdateNextSessionView(APIView):
    permission_classes = [DRFIsAuthenticated]

    @extend_schema(tags=["Students"], request=NextSessionUpdateSerializer, responses=_StudentProfileSerializer)
    def patch(self, request, student_id: int):
        if request.user.role == "student":
            return Response(
                {"detail": "فقط مشاور یا مدیریت مجاز به تنظیم زمان جلسه است."},
                status=drf_status.HTTP_403_FORBIDDEN,
            )
        profile = get_object_or_404(_get_visible_students(user=request.user), id=student_id)
        serializer = NextSessionUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        changed = []
        if "next_session_date" in serializer.validated_data:
            profile.next_session_date = serializer.validated_data["next_session_date"]
            changed.append("next_session_date")
        if "next_session_time" in serializer.validated_data:
            profile.next_session_time = serializer.validated_data["next_session_time"]
            changed.append("next_session_time")
        if changed:
            profile.save(update_fields=changed)
        return Response(_StudentProfileSerializer(profile).data)


class UpdateStudentLifecycleStatusView(APIView):
    permission_classes = [IsHeadAdvisor | IsGeneralManager]

    @extend_schema(
        tags=["Students"],
        request=inline_serializer(
            name="StudentLifecycleStatusRequest",
            fields={"lifecycle_status": serializers.ChoiceField(choices=["new", "active", "inactive"])},
        ) if "inline_serializer" in globals() else None,
        responses=StudentProfileSerializer,
    )
    def patch(self, request, student_id: int):
        from apps.students.models import StudentLifecycleStatus
        profile = get_object_or_404(get_visible_students(user=request.user), id=student_id)
        target = request.data.get("lifecycle_status")
        if target not in {StudentLifecycleStatus.NEW, StudentLifecycleStatus.ACTIVE, StudentLifecycleStatus.INACTIVE}:
            return Response(
                {"detail": "وضعیت انتخاب‌شده معتبر نیست."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        profile.lifecycle_status = target
        profile.save(update_fields=["lifecycle_status", "updated_at"])
        return Response(StudentProfileSerializer(profile).data, status=status.HTTP_200_OK)


class CreateStudentByStaffView(APIView):
    permission_classes = [IsHeadAdvisor | IsGeneralManager]

    @extend_schema(
        tags=["Students"],
        request=CreateStudentByStaffSerializer,
        responses=StudentProfileSerializer,
    )
    def post(self, request):
        from apps.students.serializers import CreateStudentByStaffSerializer
        from apps.students.services import create_student_by_staff

        serializer = CreateStudentByStaffSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = create_student_by_staff(actor=request.user, **serializer.validated_data)
        return Response(StudentProfileSerializer(profile).data, status=status.HTTP_201_CREATED)
