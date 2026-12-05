from rest_framework.permissions import BasePermission

from apps.accounts.models import UserRole
from apps.billing.selectors import has_active_subscription


class HasActiveSubscription(BasePermission):
    """
    Locks students without an active subscription out of study features.
    Staff roles bypass this check.
    """

    message = "برای دسترسی به این بخش، داشتن اشتراک فعال الزامی است."

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.role != UserRole.STUDENT:
            return True
        return has_active_subscription(student=user)