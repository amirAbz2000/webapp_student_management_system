# apps/announcements/serializers.py
from rest_framework import serializers

from apps.announcements.models import CallTask


class CallTaskSerializer(serializers.ModelSerializer):
    batch_title = serializers.CharField(source="batch.title", read_only=True, default=None)
    supporter_name = serializers.CharField(source="assigned_supporter.full_name", read_only=True, default=None)

    class Meta:
        model = CallTask
        fields = (
            "id",
            "batch_title",
            "target_phone",
            "student_name",
            "status",
            "assigned_supporter",
            "supporter_name",
            "suggested_minutes",
            "suggested_price_toman",
            "actual_minutes",
            "outcome_note",
            "claimed_at",
            "completed_at",
        )


class SingleCallTaskCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    target_phone = serializers.CharField(max_length=11)
    student_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    suggested_minutes = serializers.IntegerField(min_value=1, default=5)
    suggested_price_toman = serializers.IntegerField(min_value=0, default=0)


class ExcelBatchUploadSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    file = serializers.FileField()
    suggested_minutes = serializers.IntegerField(min_value=1, default=5)
    suggested_price_toman = serializers.IntegerField(min_value=0, default=0)


class CompleteCallTaskSerializer(serializers.Serializer):
    actual_minutes = serializers.IntegerField(min_value=1, max_value=240)
    outcome_note = serializers.CharField(required=False, allow_blank=True, default="")