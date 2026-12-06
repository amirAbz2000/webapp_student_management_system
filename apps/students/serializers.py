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
    supporter_name = serializers.CharField(source="supporter.full_name", read_only=True, default=None)
    next_session_date = JalaliDateField(read_only=True)
    advisor_alocom_link = serializers.SerializerMethodField()

    def get_advisor_alocom_link(self, obj):
        if obj.advisor:
            sp = getattr(obj.advisor, "staff_profile", None)
            if sp and sp.alocom_link:
                return sp.alocom_link
        return ""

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
            "advisor_alocom_link",
            "supporter",
            "supporter_name",
            "next_session_date",
            "next_session_time",
        )

class NextSessionUpdateSerializer(serializers.Serializer):
    next_session_date = JalaliDateField(required=False, allow_null=True)
    next_session_time = serializers.CharField(max_length=10, required=False, allow_blank=True)
