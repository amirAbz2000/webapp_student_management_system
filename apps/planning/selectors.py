import datetime

from django.db.models import QuerySet

from apps.planning.models import StudyTask
from apps.students.models import StudentProfile


def get_tasks_for_student(
    *,
    student_profile: StudentProfile,
    target_date: datetime.date | None = None,
) -> QuerySet[StudyTask]:
    qs = StudyTask.objects.filter(student=student_profile).select_related("report", "advisor")
    if target_date:
        qs = qs.filter(target_date=target_date)
    return qs.order_by("target_date", "id")