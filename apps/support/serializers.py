# apps/support/serializers.py
from rest_framework import serializers

from apps.core.fields import JalaliDateField
from apps.support.models import AdvisorEvaluation, MoodCategory, SupporterCallLog


class CreateSupporterCallLogSerializer(serializers.Serializer):
    call_date = JalaliDateField()
    duration_minutes = serializers.IntegerField(min_value=1, max_value=240)
    mood = serializers.ChoiceField(choices=MoodCategory.choices)
    private_note = serializers.CharField(required=False, allow_blank=True, default="")


class StaffSupporterCallLogSerializer(serializers.ModelSerializer):
    call_date = JalaliDateField(read_only=True)
    supporter_name = serializers.CharField(source="supporter.full_name", read_only=True)

    class Meta:
        model = SupporterCallLog
        fields = ("id", "student", "supporter_name", "call_date", "duration_minutes", "mood", "private_note", "created_at")


class StudentSupporterCallLogSerializer(serializers.ModelSerializer):
    """STRICT: Never includes private_note or internal mood rating."""

    call_date = JalaliDateField(read_only=True)
    supporter_name = serializers.CharField(source="supporter.full_name", read_only=True)

    class Meta:
        model = SupporterCallLog
        fields = ("id", "supporter_name", "call_date", "duration_minutes", "created_at")


class AdvisorEvaluationSerializer(serializers.ModelSerializer):
    advisor_id = serializers.UUIDField(write_only=True)
    advisor_name = serializers.CharField(source="advisor.full_name", read_only=True)

    class Meta:
        model = AdvisorEvaluation
        fields = ("id", "advisor_id", "advisor", "advisor_name", "month_key", "score", "evaluation_note", "updated_at")
        read_only_fields = ("id", "advisor", "advisor_name", "updated_at")