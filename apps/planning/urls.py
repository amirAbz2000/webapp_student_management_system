from django.urls import path
from apps.planning.views import (
    AdvisorSessionCreateView,
    AdvisorSessionDeleteView,
    DailyFeedbackView,
    StudentTaskListCreateView,
    StudyTaskDeleteView,
    SubmitStudyReportView,
    TaraazScoreCreateView,
)

urlpatterns = [
    path("students/<int:student_id>/tasks/", StudentTaskListCreateView.as_view(), name="planning-tasks"),
    path("tasks/<int:task_id>/", StudyTaskDeleteView.as_view(), name="planning-task-delete"),
    path("tasks/<int:task_id>/report/", SubmitStudyReportView.as_view(), name="planning-submit-report"),
    path("students/<int:student_id>/sessions/", AdvisorSessionCreateView.as_view(), name="planning-sessions"),
    path("sessions/<int:session_id>/", AdvisorSessionDeleteView.as_view(), name="planning-session-delete"),
    path("students/<int:student_id>/feedback/", DailyFeedbackView.as_view(), name="planning-feedback"),
    path("students/<int:student_id>/taraaz/", TaraazScoreCreateView.as_view(), name="planning-taraaz"),
]