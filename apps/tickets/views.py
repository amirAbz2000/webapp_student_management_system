from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.tickets.selectors import get_visible_tickets
from apps.tickets.serializers import (
    CreateTicketSerializer,
    TicketMessageSerializer,
    TicketReplySerializer,
    TicketSerializer,
)
from apps.tickets.services import close_ticket, create_ticket, reply_to_ticket


class TicketListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Tickets"],
        parameters=[
            OpenApiParameter("status", str, description="open | answered | closed"),
            OpenApiParameter("priority", str, description="normal | important | urgent"),
        ],
        responses=TicketSerializer(many=True),
    )
    def get(self, request):
        qs = get_visible_tickets(user=request.user)
        if status_param := request.query_params.get("status"):
            qs = qs.filter(status=status_param)
        if priority_param := request.query_params.get("priority"):
            qs = qs.filter(priority=priority_param)
        return Response(TicketSerializer(qs, many=True).data)

    @extend_schema(
        tags=["Tickets"],
        request=CreateTicketSerializer,
        responses={201: TicketSerializer},
    )
    def post(self, request):
        serializer = CreateTicketSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ticket = create_ticket(sender=request.user, **serializer.validated_data)
        return Response(TicketSerializer(ticket).data, status=status.HTTP_201_CREATED)


class TicketReplyView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Tickets"],
        request=TicketReplySerializer,
        responses={201: TicketMessageSerializer},
    )
    def post(self, request, ticket_id):
        ticket = get_object_or_404(get_visible_tickets(user=request.user), id=ticket_id)
        serializer = TicketReplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        msg = reply_to_ticket(user=request.user, ticket=ticket, body=serializer.validated_data["body"])
        return Response(TicketMessageSerializer(msg).data, status=status.HTTP_201_CREATED)


class TicketCloseView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Tickets"],
        request=None,
        responses={
            200: inline_serializer(
                name="TicketCloseResponse",
                fields={"status": serializers.CharField()},
            )
        },
    )
    def post(self, request, ticket_id):
        ticket = get_object_or_404(get_visible_tickets(user=request.user), id=ticket_id)
        updated = close_ticket(user=request.user, ticket=ticket)
        return Response({"status": updated.status}, status=status.HTTP_200_OK)