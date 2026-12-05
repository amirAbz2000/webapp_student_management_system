from django.db.models import QuerySet

from apps.accounts.models import User, UserRole
from apps.students.models import StudentProfile


def get_visible_students(*, user: User) -> QuerySet[StudentProfile]:
    """
    Role-based object-level visibility for StudentProfile.
    Always uses select_related to prevent N+1 queries.
    """
    qs = StudentProfile.objects.active().select_related("user", "advisor", "supporter")

    if user.role in {UserRole.GENERAL_MANAGER, UserRole.SUPPORT_MANAGER}:
        return qs
    if user.role == UserRole.HEAD_ADVISOR:
        specialty = getattr(getattr(user, "staff_profile", None), "specialty", None)
        return qs.filter(specialty=specialty) if specialty else qs.none()
    if user.role == UserRole.ADVISOR:
        return qs.filter(advisor=user)
    if user.role == UserRole.SUPPORTER:
        return qs.filter(supporter=user)
    if user.role == UserRole.STUDENT:
        return qs.filter(user=user)
    return qs.none()