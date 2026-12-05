from rest_framework.permissions import BasePermission

from apps.accounts.models import UserRole


class IsStudent(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == UserRole.STUDENT
        )


class IsAdvisor(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == UserRole.ADVISOR
        )


class IsSupporter(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == UserRole.SUPPORTER
        )


class IsHeadAdvisor(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == UserRole.HEAD_ADVISOR
        )


class IsSupportManager(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == UserRole.SUPPORT_MANAGER
        )


class IsGeneralManager(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == UserRole.GENERAL_MANAGER
        )


class IsManagerOrHeadAdvisor(BasePermission):
    """Used for staff creation endpoints."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role
            in {
                UserRole.GENERAL_MANAGER,
                UserRole.HEAD_ADVISOR,
                UserRole.SUPPORT_MANAGER,
            }
        )