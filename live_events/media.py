"""MediaMTX HTTP authorization. No client can promote a session to live."""
import uuid
from django.contrib.auth.hashers import check_password
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from .access import broadcast_artist
from .models import Broadcast


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def authorize_media(request):
    try:
        stream_id = uuid.UUID(str(request.data.get("path", "")))
    except ValueError:
        return Response(status=403)
    stream = Broadcast.objects.select_related("artist__user").filter(pk=stream_id).first()
    allowed = False
    if stream and request.data.get("action") == "publish":
        password = request.data.get("password")
        allowed = (stream.status == Broadcast.Status.PREPARING and broadcast_artist(stream.artist.user) is not None
                   and isinstance(password, str)
                   and len(password) <= 128 and bool(stream.key_digest) and check_password(password, stream.key_digest))
    elif stream and request.data.get("action") == "read":
        allowed = stream.public and stream.status == Broadcast.Status.LIVE
    return Response(status=204 if allowed else 403)


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def media_event(request):
    import os
    from secrets import compare_digest
    from django.db import transaction
    from django.utils import timezone
    from accounts.models import UserNotification
    from artists.models import FollowArtist
    from .models import BroadcastViewer

    secret = os.getenv("LIVE_MEDIA_HOOK_TOKEN", "")
    if len(secret) < 32 or not compare_digest(request.headers.get("Authorization", ""), "Bearer " + secret):
        return Response(status=403)
    try:
        stream_id = uuid.UUID(str(request.data.get("path")))
        source = uuid.UUID(str(request.data.get("connection")))
    except ValueError:
        return Response(status=400)
    event = request.data.get("event")
    with transaction.atomic():
        stream = Broadcast.objects.select_for_update().filter(pk=stream_id).first()
        if not stream:
            return Response(status=404)
        if event == "ready" and stream.status == Broadcast.Status.PREPARING:
            stream.status, stream.started_at, stream.source_id = Broadcast.Status.LIVE, timezone.now(), source
            stream.save(update_fields=["status", "started_at", "source_id"])
            if stream.public:
                followers = FollowArtist.objects.filter(artist=stream.artist).exclude(user__live_preferences__notify_broadcasts=False).values_list("user_id", flat=True)
                UserNotification.objects.bulk_create([
                    UserNotification(user_id=u, title=stream.title, message="پخش زنده آغاز شد",
                                     notification_type="live", url=f"/live/{stream.pk}") for u in followers
                ], batch_size=500)
        elif event == "offline" and stream.source_id == source and stream.status == Broadcast.Status.LIVE:
            stream.status, stream.ended_at = Broadcast.Status.ENDED, timezone.now()
            stream.save(update_fields=["status", "ended_at"])
            stream.view_sessions.update(active=False)
        elif event == "read" and stream.status == Broadcast.Status.LIVE:
            _, created = BroadcastViewer.objects.get_or_create(broadcast=stream, connection=source)
            if created:
                stream.total_views += 1
                stream.peak_viewers = max(stream.peak_viewers, stream.view_sessions.filter(active=True).count())
                stream.save(update_fields=["total_views", "peak_viewers"])
        elif event == "unread":
            BroadcastViewer.objects.update_or_create(broadcast=stream, connection=source, defaults={"active": False})
        elif event not in {"ready", "offline", "read"}:
            return Response(status=400)
    return Response(status=204)
