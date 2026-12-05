from unittest.mock import patch

import pytest
from django.core.cache import cache
from django.db import IntegrityError
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Specialty, User, UserRole
from apps.accounts.services import create_staff_member


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.mark.django_db
class TestOTPAuthentication:
    @patch("apps.accounts.services.secrets.randbelow", return_value=123456 - 100000)
    def test_student_otp_flow_and_rate_limit(self, mock_rand, api_client):
        phone = "09121112233"
        req_url = reverse("otp-request")
        verify_url = reverse("otp-verify")

        # 1. Request OTP succeeds
        res = api_client.post(req_url, {"phone": phone})
        assert res.status_code == status.HTTP_200_OK

        # 2. Immediate second request is rate-limited (429)
        res_throttled = api_client.post(req_url, {"phone": phone})
        assert res_throttled.status_code == status.HTTP_429_TOO_MANY_REQUESTS

        # 3. Verify OTP creates a new STUDENT account and returns JWT
        res_verify = api_client.post(verify_url, {"phone": phone, "code": "123456"})
        assert res_verify.status_code == status.HTTP_200_OK
        assert res_verify.data["is_new_user"] is True
        assert res_verify.data["user"]["role"] == UserRole.STUDENT
        assert "access" in res_verify.data

    @patch("apps.accounts.services.secrets.randbelow", return_value=654321 - 100000)
    def test_otp_max_attempts_lockout(self, mock_rand, api_client):
        phone = "09123334455"
        api_client.post(reverse("otp-request"), {"phone": phone})
        verify_url = reverse("otp-verify")

        # 3 wrong attempts
        for _ in range(3):
            r = api_client.post(verify_url, {"phone": phone, "code": "000000"})
            assert r.status_code == status.HTTP_400_BAD_REQUEST

        # 4th attempt with the CORRECT code must now fail because OTP was invalidated
        r_locked = api_client.post(verify_url, {"phone": phone, "code": "654321"})
        assert r_locked.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestStaffCreationAndRBAC:
    def test_unique_head_advisor_per_specialty_constraint(self):
        gm = User.objects.create_superuser(phone="09120000001", password="Password123!")
        create_staff_member(
            creator=gm,
            phone="09120000002",
            full_name="Head Tajrobi 1",
            role=UserRole.HEAD_ADVISOR,
            specialty=Specialty.TAJROBI,
        )
        with pytest.raises(IntegrityError):
            create_staff_member(
                creator=gm,
                phone="09120000003",
                full_name="Head Tajrobi 2",
                role=UserRole.HEAD_ADVISOR,
                specialty=Specialty.TAJROBI,
            )

    def test_head_advisor_can_only_create_advisor_in_own_specialty(self, api_client):
        gm = User.objects.create_superuser(phone="09120000001", password="Password123!")
        head_tajrobi = create_staff_member(
            creator=gm,
            phone="09120000010",
            full_name="Head Tajrobi",
            role=UserRole.HEAD_ADVISOR,
            specialty=Specialty.TAJROBI,
        )
        api_client.force_authenticate(user=head_tajrobi)
        url = reverse("staff-create")

        # Allowed: creating an advisor in TAJROBI
        res_ok = api_client.post(
            url,
            {
                "phone": "09120000011",
                "full_name": "Advisor Tajrobi",
                "role": UserRole.ADVISOR,
                "specialty": Specialty.TAJROBI,
            },
        )
        assert res_ok.status_code == status.HTTP_201_CREATED

        # Forbidden: creating an advisor in RIAZI
        res_forbidden = api_client.post(
            url,
            {
                "phone": "09120000012",
                "full_name": "Advisor Riazi",
                "role": UserRole.ADVISOR,
                "specialty": Specialty.RIAZI,
            },
        )
        assert res_forbidden.status_code == status.HTTP_403_FORBIDDEN