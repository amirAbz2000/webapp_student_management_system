import datetime
from decimal import Decimal
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Specialty, User, UserRole
from apps.accounts.services import create_staff_member
from apps.billing.models import Subscription, SubscriptionStatus
from apps.planning.models import PlanType
from apps.planning.services import create_study_task
from apps.plans.models import Plan, PlanPricing
from apps.students.models import ExamType, StudentLifecycleStatus
from apps.students.services import assign_staff_to_student, complete_student_profile

TEHRAN_TZ = ZoneInfo("Asia/Tehran")


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def setup_actors():
    gm = User.objects.create_superuser(phone="09120000001", password="Password123!")
    head = create_staff_member(
        creator=gm,
        phone="09120000002",
        full_name="Head Tajrobi",
        role=UserRole.HEAD_ADVISOR,
        specialty=Specialty.TAJROBI,
    )
    advisor = create_staff_member(
        creator=head,
        phone="09120000003",
        full_name="Advisor Tajrobi",
        role=UserRole.ADVISOR,
        specialty=Specialty.TAJROBI,
    )
    supporter = create_staff_member(
        creator=gm,
        phone="09120000004",
        full_name="Supporter 1",
        role=UserRole.SUPPORTER,
        specialty=Specialty.TAJROBI ,
    )
    student_user = User.objects.create_user(phone="09120000099", role=UserRole.STUDENT)
    profile = complete_student_profile(
        student_user=student_user,
        full_name="علی رضایی",
        national_id="0012345679",
        parent_phone="09129998877",
        grade="دوازدهم",
        specialty=Specialty.TAJROBI,
        exam_type=ExamType.QALAMCHI,
    )

    plan = Plan.objects.create(code="metamentor", title="متامنتور", has_supporter=True, weekly_call_quota=2)
    pricing = PlanPricing.objects.create(plan=plan, duration_months=1, price_toman=1_000_000)
    Subscription.objects.create(
        student=student_user,
        plan_pricing=pricing,
        status=SubscriptionStatus.ACTIVE,
        starts_at=timezone.now(),
        expires_at=timezone.now() + datetime.timedelta(days=30),
    )
    return {
        "head": head,
        "advisor": advisor,
        "supporter": supporter,
        "student_user": student_user,
        "profile": profile,
    }


@pytest.mark.django_db
class TestAssignmentAndStudyReportLock:
    def test_head_advisor_assigns_staff_and_activates_student(self, setup_actors):
        profile = setup_actors["profile"]
        assert profile.lifecycle_status == StudentLifecycleStatus.NEW

        updated = assign_staff_to_student(
            actor=setup_actors["head"],
            student_profile=profile,
            advisor_id=str(setup_actors["advisor"].id),
            supporter_id=str(setup_actors["supporter"].id),
        )
        assert updated.lifecycle_status == StudentLifecycleStatus.ACTIVE
        assert updated.advisor == setup_actors["advisor"]
        assert updated.supporter == setup_actors["supporter"]

    def test_report_math_and_0700_tehran_lock(self, api_client, setup_actors):
        profile = assign_staff_to_student(
            actor=setup_actors["head"],
            student_profile=setup_actors["profile"],
            advisor_id=str(setup_actors["advisor"].id),
            supporter_id=str(setup_actors["supporter"].id),
        )
        target_day = datetime.date(2026, 11, 20)
        task = create_study_task(
            advisor=setup_actors["advisor"],
            student_profile=profile,
            target_date=target_day,
            subject="زیست‌شناسی",
            topic="گفتار ۱ فصل ۲",
            plan_type=PlanType.TEST,
            planned_minutes=90,
            planned_tests=30,
        )

        api_client.force_authenticate(user=setup_actors["student_user"])
        url = reverse("planning-submit-report", kwargs={"task_id": task.id})

        # 1. At 06:59 Asia/Tehran the next day -> ALLOWED
        before_deadline = datetime.datetime(2026, 11, 21, 6, 59, 0, tzinfo=TEHRAN_TZ)
        with patch("apps.planning.services.timezone.now", return_value=before_deadline):
            res_ok = api_client.post(
                url,
                {
                    "actual_type": PlanType.TEST,
                    "actual_minutes": 85,
                    "total_tests": 30,
                    "correct_tests": 24,
                    "wrong_tests": 3,
                    "description": "عالی بود",
                },
            )
        assert res_ok.status_code == status.HTTP_200_OK
        # ((24 - 3/3) / 30) * 100 = (23 / 30) * 100 = 76.67
        assert Decimal(res_ok.data["score_percent"]) == Decimal("76.67")

        # 2. Invalid math: correct + wrong > total -> REJECTED
        with patch("apps.planning.services.timezone.now", return_value=before_deadline):
            res_bad_math = api_client.post(
                url,
                {
                    "actual_type": PlanType.TEST,
                    "actual_minutes": 85,
                    "total_tests": 10,
                    "correct_tests": 8,
                    "wrong_tests": 5,
                },
            )
        assert res_bad_math.status_code == status.HTTP_400_BAD_REQUEST

        # 3. At 07:01 Asia/Tehran the next day -> LOCKED (400)
        after_deadline = datetime.datetime(2026, 11, 21, 7, 1, 0, tzinfo=TEHRAN_TZ)
        with patch("apps.planning.services.timezone.now", return_value=after_deadline):
            res_locked = api_client.post(
                url,
                {
                    "actual_type": PlanType.TEST,
                    "actual_minutes": 85,
                    "total_tests": 30,
                    "correct_tests": 24,
                    "wrong_tests": 3,
                },
            )
        assert res_locked.status_code == status.HTTP_400_BAD_REQUEST