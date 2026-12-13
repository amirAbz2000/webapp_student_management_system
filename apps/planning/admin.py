from django.contrib import admin

from .models import AdvisorSession, DailyFeedback, StudyReport, StudyTask, TaraazScore


@admin.register(AdvisorSession)
class AdvisorSessionAdmin(admin.ModelAdmin):
    list_display = ("student", "advisor", "session_date", "note", "created_at")
    list_filter = ("session_date",)
    search_fields = ("student__user__full_name", "student__user__phone", "advisor__full_name", "note")


@admin.register(StudyTask)
class StudyTaskAdmin(admin.ModelAdmin):
    list_display = ("student", "advisor", "target_date", "subject", "plan_type", "planned_minutes")
    list_filter = ("plan_type", "target_date")
    search_fields = ("student__user__full_name", "subject", "topic")


@admin.register(DailyFeedback)
class DailyFeedbackAdmin(admin.ModelAdmin):
    list_display = ("student", "advisor", "target_date", "created_at")
    search_fields = ("student__user__full_name", "feedback_note")


@admin.register(TaraazScore)
class TaraazScoreAdmin(admin.ModelAdmin):
    list_display = ("student", "exam_title", "exam_date", "score")
    search_fields = ("student__user__full_name", "exam_title")
