from django.contrib import admin

from .models import AssignmentLog, StudentProfile


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "national_id",
        "parent_phone",
        "grade",
        "specialty",
        "exam_type",
        "lifecycle_status",
        "is_profile_complete",
        "advisor",
        "supporter",
        "next_session_date",
        "next_session_time",
    )
    list_filter = (
        "lifecycle_status",
        "is_profile_complete",
        "specialty",
        "exam_type",
        "grade",
    )
    search_fields = (
        "user__phone",
        "user__full_name",
        "national_id",
        "parent_phone",
    )
    autocomplete_fields = ("user", "advisor", "supporter")
    readonly_fields = ("created_at", "updated_at") if hasattr(StudentProfile, "created_at") else ()

    fieldsets = (
        (
            "کاربر و تکمیل پروفایل",
            {
                "fields": (
                    "user",
                    "national_id",
                    "parent_phone",
                    "is_profile_complete",
                )
            },
        ),
        (
            "اطلاعات تحصیلی و کنکوری",
            {
                "fields": (
                    "grade",
                    "specialty",
                    "exam_type",
                    "lifecycle_status",
                )
            },
        ),
        (
            "تخصیص کادر و جلسه بعدی",
            {
                "fields": (
                    "advisor",
                    "supporter",
                    "next_session_date",
                    "next_session_time",
                )
            },
        ),
    )

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.select_related("user", "advisor", "supporter")


@admin.register(AssignmentLog)
class AssignmentLogAdmin(admin.ModelAdmin):
    list_display = ("student", "advisor", "supporter", "assigned_by", "note")
    list_filter = ("advisor", "supporter")
    search_fields = ("student__user__phone", "student__user__full_name", "note")
    autocomplete_fields = ("student", "advisor", "supporter", "assigned_by")
