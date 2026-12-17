from apps.students.views import UpdateNextSessionView
# apps/students/urls.py
from django.urls import path

from apps.students.views import AssignStaffView, CompleteProfileView, CreateStudentByStaffView, StudentListView, UpdateStudentLifecycleStatusView

urlpatterns = [
    path("complete-profile/", CompleteProfileView.as_view(), name="student-complete-profile"),
    path("create/", CreateStudentByStaffView.as_view(), name="student-create-by-staff"),
    path("", StudentListView.as_view(), name="student-list"),
    path("<int:student_id>/assign/", AssignStaffView.as_view(), name="student-assign-staff"),
    path("<int:student_id>/next-session/", UpdateNextSessionView.as_view(), name="student-next-session"),
    path("<int:student_id>/status/", UpdateStudentLifecycleStatusView.as_view(), name="student-lifecycle-status"),
]