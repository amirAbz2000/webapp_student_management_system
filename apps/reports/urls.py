# apps/reports/urls.py
from django.urls import path
from apps.reports.views import (
    AdvisorWorkloadReportView,
    MonthlyRollupReportView,
    StudentProgressReportView,
    SupporterCallsReportView,
)

urlpatterns = [
    path("students/<int:student_id>/progress/", StudentProgressReportView.as_view(), name="report-student-progress"),
    path("advisors/workload/", AdvisorWorkloadReportView.as_view(), name="report-advisor-workload"),
    path("supporters/calls/", SupporterCallsReportView.as_view(), name="report-supporter-calls"),
    path("monthly-rollup/", MonthlyRollupReportView.as_view(), name="report-monthly-rollup"),
]