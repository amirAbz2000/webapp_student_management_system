from apps.accounts.serializers import UpdateMyProfileSerializer
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from apps.accounts.models import User, UserRole
from apps.accounts.permissions import IsManagerOrHeadAdvisor
from apps.accounts.serializers import (
    OTPRequestSerializer,
    OTPVerifySerializer,
    PasswordLoginSerializer,
    StaffCreateSerializer,
    StaffUpdateSerializer,
    UserSummarySerializer,
    ChangePasswordSerializer
)
from apps.accounts.services import (
    create_staff_member,
    delete_staff_member,
    update_staff_member,
    login_with_password,
    request_otp,
    verify_otp_and_login,
)


class OTPRequestView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Auth"],
        request=OTPRequestSerializer,
        responses={
            200: inline_serializer(
                name="OTPRequestResponse",
                fields={"expires_in": serializers.IntegerField()},
            )
        },
    )
    def post(self, request):
        serializer = OTPRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ttl = request_otp(phone=serializer.validated_data["phone"])
        return Response({"expires_in": ttl}, status=status.HTTP_200_OK)


class OTPVerifyView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Auth"],
        request=OTPVerifySerializer,
        responses={
            200: inline_serializer(
                name="OTPVerifyResponse",
                fields={
                    "access": serializers.CharField(),
                    "refresh": serializers.CharField(),
                    "is_new_user": serializers.BooleanField(),
                    "user": UserSummarySerializer(),
                },
            )
        },
    )
    def post(self, request):
        serializer = OTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = verify_otp_and_login(
            phone=serializer.validated_data["phone"],
            code=serializer.validated_data["code"],
        )
        return Response(
            {
                "access": result["access"],
                "refresh": result["refresh"],
                "is_new_user": result["is_new_user"],
                "user": UserSummarySerializer(result["user"]).data,
            },
            status=status.HTTP_200_OK,
        )


class PasswordLoginView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Auth"],
        request=PasswordLoginSerializer,
        responses={
            200: inline_serializer(
                name="PasswordLoginResponse",
                fields={
                    "access": serializers.CharField(),
                    "refresh": serializers.CharField(),
                    "user": UserSummarySerializer(),
                },
            )
        },
    )
    def post(self, request):
        serializer = PasswordLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = login_with_password(
            phone=serializer.validated_data["phone"],
            password=serializer.validated_data["password"],
        )
        return Response(
            {
                "access": result["access"],
                "refresh": result["refresh"],
                "user": UserSummarySerializer(result["user"]).data,
            },
            status=status.HTTP_200_OK,
        )


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Auth"], responses=UserSummarySerializer)
    def get(self, request):
        return Response(UserSummarySerializer(request.user).data)

    @extend_schema(tags=["Auth"], request=UpdateMyProfileSerializer, responses=UserSummarySerializer)
    def patch(self, request):
        serializer = UpdateMyProfileSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        user = request.user
        if "full_name" in data:
            user.full_name = data["full_name"].strip()
            user.save(update_fields=["full_name"])

        staff_fields = ("specialty", "university_major", "university_name", "national_id", "alocom_link", "bio")
        if any(f in data for f in staff_fields):
            from apps.accounts.models import StaffProfile
            sp, _ = StaffProfile.objects.get_or_create(user=user)
            changed = []
            for f in staff_fields:
                if f in data:
                    setattr(sp, f, data[f])
                    changed.append(f)
            if changed:
                sp.save(update_fields=changed)

        user.refresh_from_db()
        return Response(UserSummarySerializer(user).data)


class StaffCreateView(APIView):
    permission_classes = [IsManagerOrHeadAdvisor]

    @extend_schema(
        tags=["Auth"],
        request=StaffCreateSerializer,
        responses={201: UserSummarySerializer},
    )
    def post(self, request):
        serializer = StaffCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        staff_user = create_staff_member(creator=request.user, **serializer.validated_data)
        return Response(
            UserSummarySerializer(staff_user).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(
        tags=["Auth"],
        parameters=[
            OpenApiParameter("role", str, description="Optional filter: advisor | supporter | head_advisor"),
        ],
        responses=UserSummarySerializer(many=True),
    )
    def get(self, request):
        qs = User.objects.active().exclude(role=UserRole.STUDENT).select_related("staff_profile")
        role_filter = request.query_params.get("role")
        if role_filter:
            qs = qs.filter(role=role_filter)

        # Scope Head Advisors to advisors in their own specialty + all active supporters (for assignment)
        if request.user.role == UserRole.HEAD_ADVISOR:
            spec = getattr(getattr(request.user, "staff_profile", None), "specialty", None)
            if role_filter == UserRole.SUPPORTER:
                qs = qs.filter(role=UserRole.SUPPORTER)
            elif role_filter == UserRole.ADVISOR:
                qs = qs.filter(role=UserRole.ADVISOR, staff_profile__specialty=spec)
            else:
                qs = qs.filter(role=UserRole.SUPPORTER) | qs.filter(
                    role=UserRole.ADVISOR, staff_profile__specialty=spec
                )
        elif request.user.role == UserRole.SUPPORT_MANAGER:
            qs = qs.filter(role=UserRole.SUPPORTER)

        return Response(UserSummarySerializer(qs.distinct(), many=True).data)



class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Auth"],
        request=ChangePasswordSerializer,
        responses={200: {"type": "object", "properties": {"detail": {"type": "string"}}}},
    )
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        return Response({"detail": "رمز عبور با موفقیت تغییر یافت."})

class StaffDetailView(APIView):
    permission_classes = [IsManagerOrHeadAdvisor]

    def _get_target(self, user_id):
        from django.shortcuts import get_object_or_404
        return get_object_or_404(
            User.objects.active().exclude(role=UserRole.STUDENT).select_related("staff_profile"),
            id=user_id,
        )

    @extend_schema(tags=["Auth"], request=StaffUpdateSerializer, responses=UserSummarySerializer)
    def patch(self, request, user_id):
        target = self._get_target(user_id)
        serializer = StaffUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_staff_member(editor=request.user, target=target, **serializer.validated_data)
        return Response(UserSummarySerializer(updated).data)

    @extend_schema(tags=["Auth"], responses={204: None})
    def delete(self, request, user_id):
        target = self._get_target(user_id)
        delete_staff_member(editor=request.user, target=target)
        return Response(status=status.HTTP_204_NO_CONTENT)
