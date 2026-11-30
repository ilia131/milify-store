from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from .access import broadcast_artist
from .models import EventReminder, LiveEvent, LiveNotificationPreference


@api_view(["GET"])
@permission_classes([AllowAny])
def session(request):
    user = request.user
    profile = {"id": user.pk, "username": user.username, "can_broadcast": broadcast_artist(user) is not None} if user.is_authenticated else None
    return Response({"csrf": get_token(request), "authenticated": user.is_authenticated, "user": profile},
                    headers={"Cache-Control": "no-store"})


class PreferenceInput(serializers.Serializer):
    notify_broadcasts = serializers.BooleanField(required=True)


@api_view(["GET", "PUT"])
@permission_classes([IsAuthenticated])
def preferences(request):
    if request.method == "PUT":
        serializer = PreferenceInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        value, _ = LiveNotificationPreference.objects.update_or_create(user=request.user, defaults=serializer.validated_data)
        enabled = value.notify_broadcasts
    else:
        enabled = not LiveNotificationPreference.objects.filter(user=request.user, notify_broadcasts=False).exists()
    return Response({"notify_broadcasts": enabled})


@api_view(["PUT", "DELETE"])
@permission_classes([IsAuthenticated])
def reminder(request, pk):
    event = get_object_or_404(LiveEvent, pk=pk, online=True, starts_at__gt=timezone.now(),
                              state__in=["PUBLISHED", "SALES_OPEN", "SALES_CLOSED"])
    if request.method == "PUT":
        EventReminder.objects.get_or_create(event=event, user=request.user)
    else:
        EventReminder.objects.filter(event=event, user=request.user).delete()
    return Response(status=204)
