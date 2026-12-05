# apps/tickets/urls.py
from django.urls import path

from apps.tickets.views import TicketCloseView, TicketListCreateView, TicketReplyView

urlpatterns = [
    path("", TicketListCreateView.as_view(), name="ticket-list-create"),
    path("<uuid:ticket_id>/reply/", TicketReplyView.as_view(), name="ticket-reply"),
    path("<uuid:ticket_id>/close/", TicketCloseView.as_view(), name="ticket-close"),
]