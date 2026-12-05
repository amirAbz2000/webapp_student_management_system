import datetime
import jdatetime
import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Specialty, User
from apps.students.models import StudentProfile


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.mark.django_db
class TestReportsAndSeedCommand:
    def test_seed_command_is_idempotent(self):
        call_command("seed_metadars")
        first_user_count = User.objects.count()
        # Running a second time must not duplicate records or crash
        call_command("seed_metadars")
        assert User.objects.count() == first_user_count

    def test_student_progress_advisor_workload_and_monthly_rollup(self, api_client):
        call_command("seed_metadars")

        gm = User.objects.get(phone="09120000001")
        head_tajrobi = User.objects.get(phone="09120000011")
        head_riazi = User.objects.get(phone="09120000012")
        support_mgr = User.objects.get(phone="09120000002")
        student_profile = StudentProfile.objects.get(user__phone="09120000101")

        # 1. Student Progress Report
        api_client.force_authenticate(user=gm)
        prog_res = api_client.get(
            reverse("report-student-progress", kwargs={"student_id": student_profile.id})
        )
        assert prog_res.status_code == status.HTTP_200_OK
        assert prog_res.data["total_tasks"] == 1
        assert prog_res.data["completion_rate_percent"] == 100.0
        assert len(prog_res.data["taraaz_history"]) == 1

        # 2. Advisor Workload Report (Specialty isolation check)
        api_client.force_authenticate(user=head_tajrobi)
        wl_tajrobi = api_client.get(reverse("report-advisor-workload"))
        assert wl_tajrobi.status_code == status.HTTP_200_OK
        assert len(wl_tajrobi.data) == 1
        assert wl_tajrobi.data[0]["specialty"] == Specialty.TAJROBI

        api_client.force_authenticate(user=head_riazi)
        wl_riazi = api_client.get(reverse("report-advisor-workload"))
        assert wl_riazi.status_code == status.HTTP_200_OK
        assert len(wl_riazi.data) == 0

        # 3. Supporter Calls Report
        api_client.force_authenticate(user=support_mgr)
        sup_res = api_client.get(reverse("report-supporter-calls"))
        assert sup_res.status_code == status.HTTP_200_OK
        assert sup_res.data[0]["regular_calls"] == 1
        assert sup_res.data[0]["mood_breakdown"]["green"] == 1

        # 4. Monthly Executive Rollup (GM only)
        today_j = jdatetime.date.today()
        api_client.force_authenticate(user=support_mgr)
        forbidden_rollup = api_client.get(reverse("report-monthly-rollup"))
        assert forbidden_rollup.status_code == status.HTTP_403_FORBIDDEN

        api_client.force_authenticate(user=gm)
        rollup_res = api_client.get(
            reverse("report-monthly-rollup"),
            {"jalali_year": today_j.year, "jalali_month": today_j.month},
        )
        assert rollup_res.status_code == status.HTTP_200_OK
        assert rollup_res.data["total_revenue_toman"] == 5_200_000
        assert rollup_res.data["verified_payments"] == 1