# apps/support/urls.py
from django.urls import path

from apps.support.views import (
    AdvisorEvaluationListCreateView,
    MoodDonutReportView,
    StudentCallLogListCreateView,
)

urlpatterns = [
    path("students/<int:student_id>/calls/", StudentCallLogListCreateView.as_view(), name="support-student-calls"),
    path("mood-donut/", MoodDonutReportView.as_view(), name="support-mood-donut"),
    path("evaluations/", AdvisorEvaluationListCreateView.as_view(), name="support-advisor-evaluations"),
]