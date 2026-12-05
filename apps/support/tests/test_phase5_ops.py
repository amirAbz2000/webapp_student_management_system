import datetime
import io
from unittest.mock import patch

import openpyxl
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Specialty, User, UserRole
from apps.accounts.services import create_staff_member
from apps.announcements.models import CallTask, CallTaskStatus
from apps.billing.models import Subscription, SubscriptionStatus
from apps.notifications.models import Notification
from apps.plans.models import Plan, PlanPricing
from apps.students.models import ExamType
from apps.students.services import assign_staff_to_student, complete_student_profile
from apps.support.models import MoodCategory
from apps.tickets.models import TicketChannel, TicketPriority, TicketStatus


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def phase5_actors():
    gm = User.objects.create_superuser(phone="09120000001", password="Password123!")
    head = create_staff_member(
        creator=gm, phone="09120000002", full_name="سرمشاور تجربی",
        role=UserRole.HEAD_ADVISOR, specialty=Specialty.TAJROBI,
    )
    advisor = create_staff_member(
        creator=head, phone="09120000003", full_name="مشاور ۱",
        role=UserRole.ADVISOR, specialty=Specialty.TAJROBI,
    )
    support_manager = create_staff_member(
        creator=gm, phone="09120000004", full_name="مدیر پشتیبانی",
        role=UserRole.SUPPORT_MANAGER,
    )
    supporter_1 = create_staff_member(
        creator=support_manager, phone="09120000005", full_name="پشتیبان ۱",
        role=UserRole.SUPPORTER,
    )
    supporter_2 = create_staff_member(
        creator=support_manager, phone="09120000006", full_name="پشتیبان ۲",
        role=UserRole.SUPPORTER,
    )
    student_user = User.objects.create_user(phone="09120000099", role=UserRole.STUDENT)
    profile = complete_student_profile(
        student_user=student_user, full_name="سارا احمدی", national_id="0012345679",
        parent_phone="09129998877", grade="دوازدهم",
        specialty=Specialty.TAJROBI, exam_type=ExamType.QALAMCHI,
    )
    plan = Plan.objects.create(code="metamentor", title="متامنتور", has_supporter=True, weekly_call_quota=2)
    pricing = PlanPricing.objects.create(plan=plan, duration_months=1, price_toman=1_500_000)
    Subscription.objects.create(
        student=student_user, plan_pricing=pricing, status=SubscriptionStatus.ACTIVE,
        starts_at=timezone.now(), expires_at=timezone.now() + datetime.timedelta(days=30),
    )
    profile = assign_staff_to_student(
        actor=head, student_profile=profile,
        advisor_id=str(advisor.id), supporter_id=str(supporter_1.id),
    )
    return {
        "head": head, "advisor": advisor, "support_manager": support_manager,
        "supporter_1": supporter_1, "supporter_2": supporter_2,
        "student_user": student_user, "profile": profile,
    }


def _make_excel_file(rows: list[tuple]) -> SimpleUploadedFile:
    wb = openpyxl.Workbook()
    ws = wb.active
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return SimpleUploadedFile(
        "contacts.xlsx",
        buf.read(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@pytest.mark.django_db
class TestPhase5Operations:
    def test_private_note_is_never_exposed_to_student_and_quota_enforced(self, api_client, phase5_actors):
        url = reverse("support-student-calls", kwargs={"student_id": phase5_actors["profile"].id})
        api_client.force_authenticate(user=phase5_actors["supporter_1"])

        # Log 2 calls within the same Iranian week (Saturday Nov 21 & Sunday Nov 22, 2026)
        r1 = api_client.post(url, {
            "call_date": "1405/08/30",
            "duration_minutes": 15,
            "mood": MoodCategory.GREEN,
            "private_note": "نکته محرمانه تیم پشتیبانی",
        })
        assert r1.status_code == status.HTTP_201_CREATED
        assert r1.data["private_note"] == "نکته محرمانه تیم پشتیبانی"

        r2 = api_client.post(url, {
            "call_date": "1405/09/01",
            "duration_minutes": 20,
            "mood": MoodCategory.RED,
            "private_note": "استرس شدید پیش از آزمون",
        })
        assert r2.status_code == status.HTTP_201_CREATED

        # 3rd call in the same week exceeds MetaMentor weekly_quota=2 -> REJECTED
        r3 = api_client.post(url, {
            "call_date": "1405/09/02",
            "duration_minutes": 10,
            "mood": MoodCategory.GREEN,
        })
        assert r3.status_code == status.HTTP_400_BAD_REQUEST

        # RED mood triggered an advisor notification
        assert Notification.objects.filter(recipient=phase5_actors["advisor"]).exists()

        # Student fetches their call log -> MUST NOT contain private_note or mood
        api_client.force_authenticate(user=phase5_actors["student_user"])
        student_res = api_client.get(url)
        assert student_res.status_code == status.HTTP_200_OK
        assert len(student_res.data["calls"]) == 2
        assert "private_note" not in student_res.data["calls"][0]
        assert "mood" not in student_res.data["calls"][0]

    @patch("apps.notifications.services.send_sms_notification_task.delay")
    def test_ticket_routing_and_reply_lifecycle(self, mock_sms, api_client, phase5_actors):
        list_url = reverse("ticket-list-create")
        api_client.force_authenticate(user=phase5_actors["student_user"])

        create_res = api_client.post(list_url, {
            "channel_type": TicketChannel.STUDENT_TO_ADVISOR,
            "subject": "سوال درباره برنامه زیست",
            "body": "فصل ۳ را چگونه مرور کنم؟",
            "priority": TicketPriority.URGENT,
        })
        assert create_res.status_code == status.HTTP_201_CREATED
        ticket_id = create_res.data["id"]
        assert create_res.data["recipient"] == phase5_actors["advisor"].id

        # Advisor replies -> status changes to ANSWERED
        api_client.force_authenticate(user=phase5_actors["advisor"])
        reply_res = api_client.post(
            reverse("ticket-reply", kwargs={"ticket_id": ticket_id}),
            {"body": "ابتدا تست‌های علامت‌دار را بزن."},
        )
        assert reply_res.status_code == status.HTTP_201_CREATED

        list_res = api_client.get(list_url)
        assert list_res.data[0]["status"] == TicketStatus.ANSWERED

    def test_excel_upload_and_call_task_state_machine(self, api_client, phase5_actors):
        api_client.force_authenticate(user=phase5_actors["support_manager"])
        excel = _make_excel_file([
            ("شماره تماس", "نام"),
            ("09121110001", "محمد امینی"),
            ("9121110002", "زهرا کریمی"),  # Missing leading 0 -> auto-normalized
            ("invalid-phone", "خطا"),
        ])

        upload_res = api_client.post(
            reverse("announcement-upload-excel"),
            {
                "title": "اطلاع‌رسانی همایش دی‌ماه",
                "file": excel,
                "suggested_minutes": 5,
                "suggested_price_toman": 25000,
            },
            format="multipart",
        )
        assert upload_res.status_code == status.HTTP_201_CREATED
        assert upload_res.data["created_count"] == 2
        assert upload_res.data["skipped_count"] == 1

        task = CallTask.objects.first()
        claim_url = reverse("announcement-task-claim", kwargs={"task_id": task.id})

        # Supporter 1 claims -> status becomes MINE
        api_client.force_authenticate(user=phase5_actors["supporter_1"])
        claim_ok = api_client.post(claim_url)
        assert claim_ok.status_code == status.HTTP_200_OK
        assert claim_ok.data["status"] == CallTaskStatus.MINE

        # Supporter 2 tries to claim same task -> REJECTED
        api_client.force_authenticate(user=phase5_actors["supporter_2"])
        claim_dup = api_client.post(claim_url)
        assert claim_dup.status_code == status.HTTP_400_BAD_REQUEST

        # Supporter 1 completes task -> DONE
        api_client.force_authenticate(user=phase5_actors["supporter_1"])
        done_res = api_client.post(
            reverse("announcement-task-complete", kwargs={"task_id": task.id}),
            {"actual_minutes": 7, "outcome_note": "تایید حضور در همایش"},
        )
        assert done_res.status_code == status.HTTP_200_OK
        assert done_res.data["status"] == CallTaskStatus.DONE
        assert done_res.data["actual_minutes"] == 7