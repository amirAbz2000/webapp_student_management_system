# apps/accounts/urls.py
from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from apps.accounts.views import (
    MeView,
    OTPRequestView,
    OTPVerifyView,
    PasswordLoginView,
    StaffCreateView,
    StaffDetailView,
    ChangePasswordView ,
    MeView,
)

urlpatterns = [
    path("otp/request/", OTPRequestView.as_view(), name="otp-request"),
    path("otp/verify/", OTPVerifyView.as_view(), name="otp-verify"),
    path("login/password/", PasswordLoginView.as_view(), name="password-login"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("me/", MeView.as_view(), name="auth-me"),
    path("staff/", StaffCreateView.as_view(), name="staff-create"),
    path("staff/<uuid:user_id>/", StaffDetailView.as_view(), name="staff-detail"),
    path("change-password/", ChangePasswordView.as_view(), name="change-password"),
]