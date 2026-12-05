from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.notifications.models import Notification
from apps.notifications.selectors import get_user_notifications
from apps.notifications.serializers import NotificationSerializer
from apps.notifications.services import mark_all_as_read


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Notifications"],
        parameters=[
            OpenApiParameter("unread", bool, description="Set true to return only unread notifications"),
        ],
        responses=NotificationSerializer(many=True),
    )
    def get(self, request):
        unread_only = request.query_params.get("unread") == "true"
        qs = get_user_notifications(user=request.user, unread_only=unread_only)[:50]
        return Response(NotificationSerializer(qs, many=True).data)


class NotificationMarkReadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Notifications"],
        request=None,
        responses={
            200: inline_serializer(
                name="NotificationMarkReadResponse",
                fields={"is_read": serializers.BooleanField()},
            )
        },
    )
    def post(self, request, notification_id: int):
        notif = get_object_or_404(Notification, id=notification_id, recipient=request.user)
        if not notif.is_read:
            notif.is_read = True
            notif.save(update_fields=["is_read", "updated_at"])
        return Response({"is_read": True}, status=status.HTTP_200_OK)


class NotificationMarkAllReadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Notifications"],
        request=None,
        responses={
            200: inline_serializer(
                name="NotificationMarkAllReadResponse",
                fields={"marked_count": serializers.IntegerField()},
            )
        },
    )
    def post(self, request):
        count = mark_all_as_read(user=request.user)
        return Response({"marked_count": count}, status=status.HTTP_200_OK)