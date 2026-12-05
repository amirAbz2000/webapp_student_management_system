from rest_framework import serializers
from apps.core.fields import JalaliDateField


class TaraazPointSerializer(serializers.Serializer):
    exam_title = serializers.CharField()
    exam_date = JalaliDateField()
    score = serializers.IntegerField()


class StudentProgressReportSerializer(serializers.Serializer):
    student_id = serializers.IntegerField()
    student_name = serializers.CharField()
    total_tasks = serializers.IntegerField()
    reported_tasks = serializers.IntegerField()
    completion_rate_percent = serializers.FloatField()
    planned_minutes = serializers.IntegerField()
    actual_minutes = serializers.IntegerField()
    planned_tests = serializers.IntegerField()
    actual_tests = serializers.IntegerField()
    avg_score_percent = serializers.DecimalField(max_digits=6, decimal_places=2, allow_null=True)
    taraaz_history = TaraazPointSerializer(many=True)


class AdvisorWorkloadItemSerializer(serializers.Serializer):
    advisor_id = serializers.UUIDField()
    full_name = serializers.CharField()
    specialty = serializers.CharField(allow_null=True)
    active_students = serializers.IntegerField()
    max_capacity = serializers.IntegerField()
    utilization_percent = serializers.FloatField()
    tasks_last_7_days = serializers.IntegerField()
    latest_evaluation_score = serializers.IntegerField(allow_null=True)


class SupporterCallsReportItemSerializer(serializers.Serializer):
    supporter_id = serializers.UUIDField()
    full_name = serializers.CharField()
    regular_calls = serializers.IntegerField()
    regular_minutes = serializers.IntegerField()
    mood_breakdown = serializers.DictField(child=serializers.IntegerField())
    announcement_calls = serializers.IntegerField()
    announcement_minutes = serializers.IntegerField()
    announcement_commission_toman = serializers.IntegerField()


class MonthlyRollupSerializer(serializers.Serializer):
    jalali_year = serializers.IntegerField()
    jalali_month = serializers.IntegerField()
    total_revenue_toman = serializers.IntegerField()
    verified_payments = serializers.IntegerField()
    new_subscriptions_by_plan = serializers.ListField(child=serializers.DictField())
    students_by_lifecycle = serializers.DictField(child=serializers.IntegerField())
    total_study_hours = serializers.FloatField()
    total_support_calls = serializers.IntegerField()