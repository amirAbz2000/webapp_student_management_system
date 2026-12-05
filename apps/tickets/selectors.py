# apps/tickets/selectors.py
from django.db.models import Q, QuerySet

from apps.accounts.models import User, UserRole
from apps.tickets.models import Ticket, TicketChannel


def get_visible_tickets(*, user: User) -> QuerySet[Ticket]:
    qs = (Ticket.objects
          .select_related("sender", "recipient")
          .prefetch_related("messages__sender"))

    if user.role == UserRole.GENERAL_MANAGER:
        return qs
    if user.role == UserRole.SUPPORT_MANAGER:
        return qs.filter(
            Q(sender=user)
            | Q(recipient=user)
            | Q(channel_type__in=[
                TicketChannel.SUPPORTER_TO_MANAGER,
                TicketChannel.STUDENT_TO_SUPPORTER])
        )
    if user.role == UserRole.HEAD_ADVISOR:
        specialty = getattr(
            getattr(user, "staff_profile", None),
                            "specialty",
                            None)
        return qs.filter(
            Q(sender=user)
            | Q(recipient=user)
            | Q(sender__staff_profile__specialty=specialty)
            | Q(recipient__staff_profile__specialty=specialty)
        )
    return qs.filter(Q(sender=user) | Q(recipient=user))