# apps/tickets/services.py
from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import StaffProfile, User, UserRole
from apps.notifications.services import notify_user
from apps.tickets.models import (
    Ticket,
    TicketChannel,
    TicketMessage,
    TicketPriority,
    TicketStatus,
)


def _resolve_ticket_recipient(*, sender: User, channel_type: str) -> User:
    """Enforces the exact organizational routing rules for Metadars."""
    if channel_type == TicketChannel.STUDENT_TO_ADVISOR:
        if sender.role != UserRole.STUDENT:
            raise PermissionDenied("این کانال فقط برای دانش‌آموزان است.")
        advisor = getattr(getattr(sender, "student_profile", None), "advisor", None)
        if not advisor:
            raise ValidationError({"detail": "هنوز مشاوری برای شما تخصیص داده نشده است."})
        return advisor

    if channel_type == TicketChannel.STUDENT_TO_SUPPORTER:
        if sender.role != UserRole.STUDENT:
            raise PermissionDenied("این کانال فقط برای دانش‌آموزان است.")
        supporter = getattr(getattr(sender, "student_profile", None), "supporter", None)
        if not supporter:
            raise ValidationError({"detail": "پشتیبانی برای شما تخصیص داده نشده است."})
        return supporter

    if channel_type == TicketChannel.ADVISOR_TO_HEAD:
        if sender.role != UserRole.ADVISOR:
            raise PermissionDenied("این کانال فقط برای مشاوران است.")
        specialty = getattr(getattr(sender, "staff_profile", None), "specialty", None)
        head_profile = (
            StaffProfile.objects.select_related("user")
            .filter(specialty=specialty, is_head_advisor=True, user__is_active=True)
            .first()
        )
        if not head_profile:
            raise ValidationError({"detail": "سرمشاور فعالی برای رشته شما یافت نشد."})
        return head_profile.user

    if channel_type == TicketChannel.SUPPORTER_TO_MANAGER:
        if sender.role != UserRole.SUPPORTER:
            raise PermissionDenied("این کانال فقط برای پشتیبانان است.")
        manager = User.objects.filter(role=UserRole.SUPPORT_MANAGER, is_active=True).first()
        if not manager:
            raise ValidationError({"detail": "مدیر پشتیبانی فعالی در سیستم ثبت نشده است."})
        return manager

    raise ValidationError({"channel_type": "کانال تیکت نامعتبر است."})


@transaction.atomic
def create_ticket(
    *,
    sender: User,
    channel_type: str,
    subject: str,
    body: str,
    priority: str = TicketPriority.NORMAL,
) -> Ticket:
    recipient = _resolve_ticket_recipient(sender=sender, channel_type=channel_type)

    ticket = Ticket.objects.create(
        sender=sender,
        recipient=recipient,
        channel_type=channel_type,
        subject=subject,
        priority=priority,
        status=TicketStatus.OPEN,
    )
    TicketMessage.objects.create(ticket=ticket, sender=sender, body=body)

    notify_user(
        recipient=recipient,
        title=f"تیکت جدید: {subject}",
        message=f"از طرف {sender.full_name or sender.phone}",
        send_sms=(priority == TicketPriority.URGENT),
    )
    return ticket


@transaction.atomic
def reply_to_ticket(*, user: User, ticket: Ticket, body: str) -> TicketMessage:
    if ticket.status == TicketStatus.CLOSED:
        raise ValidationError({"detail": "این تیکت بسته شده است و امکان ارسال پاسخ وجود ندارد."})

    if user.id not in {ticket.sender_id, ticket.recipient_id}:
        raise PermissionDenied("شما فقط می‌توانید به تیکت‌های خودتان پاسخ دهید.")

    msg = TicketMessage.objects.create(ticket=ticket, sender=user, body=body)

    ticket.status = TicketStatus.ANSWERED if user.id == ticket.recipient_id else TicketStatus.OPEN
    ticket.save(update_fields=["status", "updated_at"])

    other_party = ticket.sender if user.id == ticket.recipient_id else ticket.recipient
    notify_user(
        recipient=other_party,
        title=f"پاسخ جدید به تیکت: {ticket.subject}",
        message=body[:120],
        send_sms=False,
    )
    return msg


@transaction.atomic
def close_ticket(*, user: User, ticket: Ticket) -> Ticket:
    if user.id not in {ticket.sender_id, ticket.recipient_id} and user.role not in {
        UserRole.SUPPORT_MANAGER,
        UserRole.HEAD_ADVISOR,
        UserRole.GENERAL_MANAGER,
    }:
        raise PermissionDenied("شما مجاز به بستن این تیکت نیستید.")

    ticket.status = TicketStatus.CLOSED
    ticket.save(update_fields=["status", "updated_at"])
    return ticket