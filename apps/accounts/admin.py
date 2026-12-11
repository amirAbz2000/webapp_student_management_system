from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.db.models import QuerySet

from apps.billing.models import Subscription
from apps.students.models import StudentProfile
from .models import StaffProfile, User


class StaffProfileInline(admin.StackedInline):
    model = StaffProfile
    can_delete = False
    extra = 0
    fields = (
        "specialty",
        "max_capacity",
        "university_major",
        "university_name",
        "national_id",
        "alocom_link",
    )




class StudentProfileInline(admin.StackedInline):
    model = StudentProfile
    fk_name = "user"
    can_delete = False
    extra = 0
    autocomplete_fields = ("advisor", "supporter")
    fields = (
        "grade",
        "specialty",
        "exam_type",
        "national_id",
        "parent_phone",
        "lifecycle_status",
        "is_profile_complete",
        "advisor",
        "supporter",
        "next_session_date",
        "next_session_time",
    )




class SubscriptionInline(admin.TabularInline):
    model = Subscription
    fk_name = "student"
    extra = 0
    fields = ("plan_pricing", "status", "starts_at", "expires_at")


@admin.register(User)
class CustomUserAdmin(BaseUserAdmin):
    list_per_page = 25
    ordering = ("-created_at",) if hasattr(User, "created_at") else ("phone",)
    list_display = (
        "phone",
        "full_name",
        "role",
        "is_active",
        "is_staff",
        "is_deleted_display",
    )
    list_filter = ("role", "is_active", "is_staff")
    search_fields = ("phone", "full_name")
    inlines = (StaffProfileInline, StudentProfileInline, SubscriptionInline)

    fieldsets = (
        (None, {"fields": ("phone", "password")}),
        ("اطلاعات فردی و نقش", {"fields": ("full_name", "role")}),
        (
            "دسترسی‌ها",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("تاریخ‌ها", {"fields": ("last_login",)}),
    )

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("phone", "full_name", "role", "password1", "password2"),
            },
        ),
    )

    actions = ("activate_users", "deactivate_users", "restore_soft_deleted_users")

    def get_queryset(self, request):
        all_objs = getattr(User, "all_objects", None)
        if all_objs is not None:
            return all_objs.select_related("staff_profile", "student_profile")
        return super().get_queryset(request).select_related("staff_profile", "student_profile")

    @admin.display(boolean=True, description="حذف‌شده")
    def is_deleted_display(self, obj: User) -> bool:
        return bool(getattr(obj, "is_deleted", False) or getattr(obj, "deleted_at", None))

    @admin.action(description="فعال کردن کاربران انتخاب‌شده")
    def activate_users(self, request, queryset: QuerySet):
        updated = queryset.update(is_active=True)
        self.message_user(request, f"{updated} کاربر فعال شدند.", messages.SUCCESS)

    @admin.action(description="غیرفعال کردن کاربران انتخاب‌شده")
    def deactivate_users(self, request, queryset: QuerySet):
        updated = queryset.update(is_active=False)
        self.message_user(request, f"{updated} کاربر غیرفعال شدند.", messages.WARNING)

    @admin.action(description="بازیابی کاربران حذف‌شده (Soft Delete)")
    def restore_soft_deleted_users(self, request, queryset: QuerySet):
        restored = 0
        for user in queryset:
            if hasattr(user, "restore") and callable(user.restore):
                user.restore()
                restored += 1
            else:
                updates = {}
                if hasattr(user, "is_deleted"):
                    updates["is_deleted"] = False
                if hasattr(user, "deleted_at"):
                    updates["deleted_at"] = None
                updates["is_active"] = True
                User.objects.filter(pk=user.pk).update(**updates)
                restored += 1
        self.message_user(request, f"{restored} کاربر بازیابی شدند.", messages.SUCCESS)


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "specialty", "max_capacity", "university_name")
    list_filter = ("specialty",)
    search_fields = ("user__phone", "user__full_name", "university_name", "national_id")
    autocomplete_fields = ("user",)
