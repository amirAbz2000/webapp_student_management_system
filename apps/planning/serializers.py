# apps/planning/serializers.py
from rest_framework import serializers

from apps.core.fields import JalaliDateField
from apps.planning.models import (
    AdvisorSession,
    DailyFeedback,
    StudyReport,
    StudyTask,
    TaraazScore,
)


class StudyReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = StudyReport
        fields = (
            "id",
            "actual_type",
            "actual_minutes",
            "total_tests",
            "correct_tests",
            "wrong_tests",
            "score_percent",
            "description",
            "updated_at",
        )
        read_only_fields = ("id", "score_percent", "updated_at")


class StudyTaskSerializer(serializers.ModelSerializer):
    target_date = JalaliDateField()
    report = StudyReportSerializer(read_only=True)

    class Meta:
        model = StudyTask
        fields = (
            "id",
            "target_date",
            "subject",
            "topic",
            "plan_type",
            "planned_minutes",
            "planned_tests",
            "report",
        )


class AdvisorSessionSerializer(serializers.ModelSerializer):
    session_date = JalaliDateField()
    next_session_date = JalaliDateField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = AdvisorSession
        fields = ("id", "session_date", "note", "next_session_date")


class DailyFeedbackSerializer(serializers.ModelSerializer):
    target_date = JalaliDateField()

    class Meta:
        model = DailyFeedback
        fields = ("id", "target_date", "feedback_note")


class TaraazScoreSerializer(serializers.ModelSerializer):
    exam_date = JalaliDateField()

    class Meta:
        model = TaraazScore
        fields = ("id", "exam_title", "exam_date", "score")