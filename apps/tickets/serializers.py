# apps/tickets/serializers.py
from rest_framework import serializers

from apps.tickets.models import Ticket, TicketChannel, TicketMessage, TicketPriority


class TicketMessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(
        source="sender.full_name", read_only=True)
    sender_role = serializers.CharField(
        source="sender.role", read_only=True)

    class Meta:
        model = TicketMessage
        fields = (
            "id", "sender", "sender_name",
            "sender_role", "body", "created_at")


class TicketSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(
        source="sender.full_name", read_only=True)
    recipient_name = serializers.CharField(
        source="recipient.full_name", read_only=True)
    messages = TicketMessageSerializer(
        many=True, read_only=True)

    class Meta:
        model = Ticket
        fields = (
            "id",
            "sender",
            "sender_name",
            "recipient",
            "recipient_name",
            "channel_type",
            "subject",
            "priority",
            "status",
            "created_at",
            "updated_at",
            "messages",
        )


class CreateTicketSerializer(serializers.Serializer):
    channel_type = serializers.ChoiceField(
        choices=TicketChannel.choices)
    subject = serializers.CharField(max_length=200)
    body = serializers.CharField()
    priority = serializers.ChoiceField(
        choices=TicketPriority.choices, default=TicketPriority.NORMAL)


class TicketReplySerializer(serializers.Serializer):
    body = serializers.CharField()