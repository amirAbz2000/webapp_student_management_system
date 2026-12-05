import uuid

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


class TicketChannel(models.TextChoices):
    STUDENT_TO_ADVISOR = "student_to_advisor", "دانش‌آموز به مشاور"
    STUDENT_TO_SUPPORTER = "student_to_supporter", "دانش‌آموز به پشتیبان"
    ADVISOR_TO_HEAD = "advisor_to_head", "مشاور به سرمشاور"
    SUPPORTER_TO_MANAGER = "supporter_to_manager", "پشتیبان به مدیر پشتیبانی"


class TicketPriority(models.TextChoices):
    NORMAL = "normal", "عادی"
    IMPORTANT = "important", "مهم"
    URGENT = "urgent", "فوری"


class TicketStatus(models.TextChoices):
    OPEN = "open", "باز"
    ANSWERED = "answered", "پاسخ داده شده"
    CLOSED = "closed", "بسته شده"


class Ticket(TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_tickets",
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_tickets",
    )
    channel_type = models.CharField(max_length=30, choices=TicketChannel.choices, db_index=True)
    subject = models.CharField(max_length=200)
    priority = models.CharField(
        max_length=15,
        choices=TicketPriority.choices,
        default=TicketPriority.NORMAL,
        db_index=True,
    )
    status = models.CharField(
        max_length=15,
        choices=TicketStatus.choices,
        default=TicketStatus.OPEN,
        db_index=True,
    )

    class Meta:
        db_table = "tickets_ticket"
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["recipient", "status", "priority"]),
            models.Index(fields=["sender", "status"]),
        ]


class TicketMessage(TimeStampedModel):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    body = models.TextField()

    class Meta:
        db_table = "tickets_message"
        ordering = ["created_at"]