# apps/students/serializers.py
from rest_framework import serializers

from apps.accounts.models import Specialty
from apps.core.fields import JalaliDateField
from apps.students.models import ExamType, StudentProfile


class CompleteProfileSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    national_id = serializers.CharField(min_length=10, max_length=10)
    parent_phone = serializers.CharField(min_length=11, max_length=11)
    grade = serializers.CharField(max_length=30)
    specialty = serializers.ChoiceField(choices=Specialty.choices)
    exam_type = serializers.ChoiceField(choices=ExamType.choices)


class AssignStaffSerializer(serializers.Serializer):
    advisor_id = serializers.UUIDField()
    supporter_id = serializers.UUIDField(required=False, allow_null=True)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class StudentProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    phone = serializers.CharField(source="user.phone", read_only=True)
    advisor_name = serializers.CharField(source="advisor.full_name", read_only=True, default=None)
    advisor_phone = serializers.CharField(source="advisor.phone", read_only=True, default="")
    supporter_name = serializers.CharField(source="supporter.full_name", read_only=True, default=None)
    next_session_date = JalaliDateField(read_only=True)
    advisor_alocom_link = serializers.SerializerMethodField()
    plan_code = serializers.SerializerMethodField()
    plan_title = serializers.SerializerMethodField()
    has_supporter = serializers.SerializerMethodField()
    duration_months = serializers.SerializerMethodField()
    remaining_days = serializers.SerializerMethodField()
    expires_at = serializers.SerializerMethodField()
    weekly_call_quota = serializers.SerializerMethodField()

    def get_advisor_alocom_link(self, obj):
        if obj.advisor:
            sp = getattr(obj.advisor, "staff_profile", None)
            if sp and sp.alocom_link:
                return sp.alocom_link
        return ""


    def _get_active_sub(self, obj):
        if not hasattr(obj, "_cached_active_sub"):
            from apps.billing.selectors import get_active_subscription
            obj._cached_active_sub = get_active_subscription(student=obj.user)
        return obj._cached_active_sub

    def get_plan_code(self, obj):
        sub = self._get_active_sub(obj)
        return sub.plan_pricing.plan.code if sub else ""

    def get_plan_title(self, obj):
        sub = self._get_active_sub(obj)
        return sub.plan_pricing.plan.title if sub else ""

    def get_has_supporter(self, obj):
        sub = self._get_active_sub(obj)
        return bool(sub.plan_pricing.plan.has_supporter) if sub else bool(obj.supporter_id)

    def get_duration_months(self, obj):
        sub = self._get_active_sub(obj)
        return sub.plan_pricing.duration_months if sub else 0

    def get_remaining_days(self, obj):
        sub = self._get_active_sub(obj)
        if sub and sub.expires_at:
            import math
            from django.utils import timezone

            seconds = (sub.expires_at - timezone.now()).total_seconds()
            return max(0, math.ceil(seconds / 86400)) if seconds > 0 else 0
        return 0

    def get_expires_at(self, obj):
        sub = self._get_active_sub(obj)
        return sub.expires_at.isoformat() if (sub and sub.expires_at) else None

    def get_weekly_call_quota(self, obj):
        sub = self._get_active_sub(obj)
        return sub.plan_pricing.plan.weekly_call_quota if sub else 0

    class Meta:
        model = StudentProfile
        fields = (
            "id",
            "full_name",
            "phone",
            "national_id",
            "parent_phone",
            "grade",
            "specialty",
            "exam_type",
            "lifecycle_status",
            "is_profile_complete",
            "advisor",
            "advisor_name",
            "advisor_phone",
            "advisor_alocom_link",
            "supporter",
            "supporter_name",
            "next_session_date",
            "next_session_time",
            "plan_code",
            "plan_title",
            "has_supporter",
            "duration_months",
            "remaining_days",
            "expires_at",
            "weekly_call_quota",
        )



class CreateStudentByStaffSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    phone = serializers.CharField(min_length=11, max_length=11)
    national_id = serializers.CharField(required=False, allow_blank=True, default="")
    parent_phone = serializers.CharField(required=False, allow_blank=True, default="")
    grade = serializers.CharField(max_length=50)
    specialty = serializers.ChoiceField(choices=Specialty.choices)
    exam_type = serializers.ChoiceField(
        choices=ExamType.choices,
        required=False,
        default=ExamType.QALAMCHI,
    )
    plan_code = serializers.ChoiceField(
        choices=[("metaplan", "متاپلن"), ("metamentor", "متامنتور"), ("metaplus", "متاپلاس")],
        required=False,
        default="metaplus",
    )
    duration_months = serializers.ChoiceField(
        choices=[1, 3, 6, 9],
        required=False,
        default=1,
    )


class NextSessionUpdateSerializer(serializers.Serializer):
    next_session_date = JalaliDateField(required=False, allow_null=True)
    next_session_time = serializers.CharField(max_length=10, required=False, allow_blank=True)
