import datetime
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Specialty, StaffProfile, User, UserRole
from apps.billing.models import Payment, PaymentStatus, Subscription, SubscriptionStatus
from apps.planning.models import PlanType, StudyReport, StudyTask, TaraazScore
from apps.plans.models import Plan, PlanPricing
from apps.students.models import ExamType, StudentLifecycleStatus, StudentProfile
from apps.support.models import MoodCategory, SupporterCallLog


class Command(BaseCommand):
    help = "Seeds Metadars with Plans, Pricing, Staff roles, and demo Students (idempotent)."

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write("Seeding Metadars data...")

        # 1. Data-driven Plans & 1/3/6/9-month Pricing (Integer Toman)
        plan_specs = [
            {
                "code": "metaplan",
                "title": "متاپلن",
                "has_supporter": False,
                "weekly_call_quota": 0,
                "weekly_advisor_sessions": 1,
                "sort_order": 1,
                "prices": {1: (790_000, 950_000), 3: (2_190_000, 2_850_000), 6: (4_100_000, 5_700_000), 9: (5_800_000, 8_550_000)},
            },
            {
                "code": "metamentor",
                "title": "متامنتور",
                "has_supporter": True,
                "weekly_call_quota": 2,
                "weekly_advisor_sessions": 1,
                "sort_order": 2,
                "prices": {1: (1_290_000, 1_500_000), 3: (3_590_000, 4_500_000), 6: (6_700_000, 9_000_000), 9: (9_500_000, 13_500_000)},
            },
            {
                "code": "metaplus",
                "title": "متاپلاس",
                "has_supporter": True,
                "weekly_call_quota": 4,
                "weekly_advisor_sessions": 2,
                "sort_order": 3,
                "prices": {1: (1_890_000, 2_200_000), 3: (5_200_000, 6_600_000), 6: (9_800_000, 13_200_000), 9: (13_900_000, 19_800_000)},
            },
        ]

        pricing_map = {}
        for spec in plan_specs:
            plan, _ = Plan.objects.update_or_create(
                code=spec["code"],
                defaults={
                    "title": spec["title"],
                    "has_supporter": spec["has_supporter"],
                    "weekly_call_quota": spec["weekly_call_quota"],
                    "weekly_advisor_sessions": spec["weekly_advisor_sessions"],
                    "sort_order": spec["sort_order"],
                },
            )
            for months, (price, old_price) in spec["prices"].items():
                pp, _ = PlanPricing.objects.update_or_create(
                    plan=plan,
                    duration_months=months,
                    defaults={"price_toman": price, "old_price_toman": old_price},
                )
                pricing_map[(spec["code"], months)] = pp

        # 2. Core Staff Accounts (password: Metadars123!)
        default_pw = "Metadars123!"

        def ensure_user(phone, full_name, role, specialty=None, is_head=False, is_superuser=False):
            user, created = User.objects.get_or_create(
                phone=phone,
                defaults={
                    "full_name": full_name,
                    "role": role,
                    "is_staff": is_superuser,
                    "is_superuser": is_superuser,
                },
            )
            if created:
                user.set_password(default_pw)
                user.save(update_fields=["password"])
            if role in {UserRole.ADVISOR, UserRole.HEAD_ADVISOR, UserRole.SUPPORTER}:
                StaffProfile.objects.update_or_create(
                    user=user,
                    defaults={"specialty": specialty, "is_head_advisor": is_head, "max_capacity": 40},
                )
            return user

        ensure_user("09120000001", "مدیر کل متادرس", UserRole.GENERAL_MANAGER, is_superuser=True)
        ensure_user("09120000002", "مدیر پشتیبانی", UserRole.SUPPORT_MANAGER)

        # One Head Advisor per Specialty
        head_phones = [
            ("09120000011", "سرمشاور تجربی", Specialty.TAJROBI),
            ("09120000012", "سرمشاور ریاضی", Specialty.RIAZI),
            ("09120000013", "سرمشاور انسانی", Specialty.ENSANI),
            ("09120000014", "سرمشاور فرهنگیان", Specialty.FARHANGIAN),
            ("09120000015", "سرمشاور متوسطه اول", Specialty.MOTAVASETEH_1),
        ]
        for phone, name, spec in head_phones:
            ensure_user(phone, name, UserRole.HEAD_ADVISOR, specialty=spec, is_head=True)

        advisor_tajrobi = ensure_user("09120000021", "دکتر رضایی (مشاور تجربی)", UserRole.ADVISOR, specialty=Specialty.TAJROBI)
        supporter_1 = ensure_user("09120000031", "خانم کریمی (پشتیبان)", UserRole.SUPPORTER)

        # 3. Demo Active Student with Subscription, Tasks, Report, Taraaz & Call Log
        student_user = ensure_user("09120000101", "پارسا محمدی", UserRole.STUDENT)
        profile, _ = StudentProfile.objects.update_or_create(
            user=student_user,
            defaults={
                "national_id": "0012345679",
                "parent_phone": "09129991122",
                "grade": "دوازدهم",
                "specialty": Specialty.TAJROBI,
                "exam_type": ExamType.QALAMCHI,
                "lifecycle_status": StudentLifecycleStatus.ACTIVE,
                "is_profile_complete": True,
                "advisor": advisor_tajrobi,
                "supporter": supporter_1,
            },
        )

        now = timezone.now()
        sub, sub_created = Subscription.objects.get_or_create(
            student=student_user,
            status=SubscriptionStatus.ACTIVE,
            defaults={
                "plan_pricing": pricing_map[("metaplus", 3)],
                "starts_at": now - datetime.timedelta(days=5),
                "expires_at": now + datetime.timedelta(days=85),
            },
        )
        if sub_created:
            Payment.objects.create(
                subscription=sub,
                amount_toman=sub.plan_pricing.price_toman,
                track_id="SEED-TRACK-1001",
                ref_number="SEED-REF-1001",
                status=PaymentStatus.VERIFIED,
                paid_at=now - datetime.timedelta(days=5),
            )

        today = timezone.localdate()
        task, task_created = StudyTask.objects.get_or_create(
            student=profile,
            target_date=today,
            subject="زیست‌شناسی",
            defaults={
                "advisor": advisor_tajrobi,
                "topic": "فصل ۳ دوازدهم - انتقال اطلاعات در نسل‌ها",
                "plan_type": PlanType.TEST,
                "planned_minutes": 90,
                "planned_tests": 40,
            },
        )
        if task_created:
            StudyReport.objects.create(
                task=task,
                actual_type=PlanType.TEST,
                actual_minutes=95,
                total_tests=40,
                correct_tests=31,
                wrong_tests=6,
                score_percent=72.50,
                description="تست‌های ترکیبی خوب پیش رفت.",
            )
            TaraazScore.objects.create(
                student=profile,
                exam_title="آزمون قلم‌چی آبان",
                exam_date=today - datetime.timedelta(days=3),
                score=6450,
            )
            SupporterCallLog.objects.create(
                student=profile,
                supporter=supporter_1,
                call_date=today - datetime.timedelta(days=1),
                duration_minutes=15,
                mood=MoodCategory.GREEN,
                private_note="انگیزه بالا و پایبندی کامل به برنامه.",
            )

        self.stdout.write(self.style.SUCCESS("Seed complete! Demo password for all accounts: Metadars123!"))
        self.stdout.write("  GM: 09120000001 | SupportMgr: 09120000002 | Head(Tajrobi): 09120000011")
        self.stdout.write("  Advisor: 09120000021 | Supporter: 09120000031 | Student: 09120000101")