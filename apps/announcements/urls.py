# apps/announcements/urls.py
from django.urls import path

from apps.announcements.views import (
    CallTaskListCreateView,
    ClaimCallTaskView,
    CompleteCallTaskView,
    ExcelAnnouncementUploadView,
    SupporterMonthlyCallReportView,
)

urlpatterns = [
    path("tasks/", CallTaskListCreateView.as_view(), name="announcement-task-list-create"),
    path("upload-excel/", ExcelAnnouncementUploadView.as_view(), name="announcement-upload-excel"),
    path("tasks/<int:task_id>/claim/", ClaimCallTaskView.as_view(), name="announcement-task-claim"),
    path("tasks/<int:task_id>/complete/", CompleteCallTaskView.as_view(), name="announcement-task-complete"),
    path("monthly-report/", SupporterMonthlyCallReportView.as_view(), name="announcement-monthly-report"),
]