from django.contrib import admin

from apps.tickets.models import Ticket, TicketMessage


class TicketMessageInline(admin.TabularInline):
    model = TicketMessage
    extra = 0
    fields = ("sender", "body", "created_at")
    readonly_fields = ("created_at",)
    raw_id_fields = ("sender",)
    ordering = ("created_at",)

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("sender")


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = (
        "subject",
        "sender",
        "recipient",
        "channel_type",
        "priority",
        "status",
        "created_at",
        "updated_at",
    )
    list_filter = ("channel_type", "status", "priority", "created_at")
    search_fields = (
        "subject",
        "sender__full_name",
        "sender__phone",
        "recipient__full_name",
        "recipient__phone",
        "messages__body",
    )
    list_select_related = ("sender", "recipient")
    raw_id_fields = ("sender", "recipient")
    readonly_fields = ("id", "created_at", "updated_at")
    inlines = (TicketMessageInline,)
    list_per_page = 25


@admin.register(TicketMessage)
class TicketMessageAdmin(admin.ModelAdmin):
    list_display = ("ticket", "sender", "short_body", "created_at")
    list_filter = ("created_at",)
    search_fields = (
        "body",
        "ticket__subject",
        "sender__full_name",
        "sender__phone",
    )
    list_select_related = ("ticket", "sender")
    raw_id_fields = ("ticket", "sender")
    readonly_fields = ("created_at", "updated_at")
    list_per_page = 25

    @admin.display(description="متن پیام")
    def short_body(self, obj):
        text = obj.body or ""
        return text if len(text) <= 80 else f"{text[:80]}..."
