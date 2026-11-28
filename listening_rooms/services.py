import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from subscriptions.access import song_subscription_access
from subscriptions.models import Subscription

from .models import ListeningRoom, RoomParticipant

logger = logging.getLogger(__name__)


def group_name(room_id):
    return f"listening.{room_id}"


def active_rooms():
    now = timezone.now()
    return ListeningRoom.objects.filter(
        closed_at__isnull=True, subscription__status="ACTIVE",
        subscription__started_at__lte=now, subscription__expires_at__gt=now,
        subscription__user_id=F("host_id"),
        subscription__plan__listening_capacity=F("capacity"),
        host__is_active=True,
    )


def lock_user(user):
    get_user_model().objects.select_for_update().get(pk=user.pk)


@transaction.atomic
def create_room(user):
    lock_user(user)
    now = timezone.now()
    if active_rooms().filter(participants__user=user).exists():
        raise ValidationError("Leave your active room first.")
    ListeningRoom.objects.filter(
        host=user, closed_at__isnull=True,
    ).exclude(pk__in=active_rooms().values("pk")).update(closed_at=now, playing=False)
    subscription = Subscription.objects.filter(
        user=user, status="ACTIVE", started_at__lte=now, expires_at__gt=now,
        plan__listening_capacity__in=[2, 6],
    ).select_related("plan").order_by("-expires_at", "pk").first()
    if subscription is None:
        raise PermissionDenied("An active Duo or Family subscription is required.")
    room = ListeningRoom.objects.create(
        host=user, subscription=subscription, capacity=subscription.plan.listening_capacity,
    )
    RoomParticipant.objects.create(room=room, user=user)
    return room


def member_room(room_id, user, *, lock=False, host=False):
    rooms = active_rooms()
    if lock:
        rooms = rooms.select_for_update(of=("self",))
    room = rooms.filter(pk=room_id, participants__user=user).first()
    if room is None:
        raise NotFound()
    if host and room.host_id != user.pk:
        raise PermissionDenied("Only the host can do this.")
    return room


def check_song(song, users):
    if not song or not song.is_published or not song.track:
        raise ValidationError("This song is unavailable for playback.")
    if any(not song_subscription_access(song, user)["can_play"] for user in users):
        raise PermissionDenied("Every participant needs access to this song.")


def room_users(room):
    return get_user_model().objects.filter(roomparticipant__room=room)


def notify(room_id):
    def send():
        try:
            async_to_sync(get_channel_layer().group_send)(
                group_name(room_id), {"type": "room.changed"},
            )
        except Exception:
            logger.exception("Room update delivery failed for %s", room_id)

    transaction.on_commit(send)


def playback_position(room, now):
    elapsed = max(0, int((now - room.updated_at).total_seconds() * 1000)) if room.playing else 0
    position = room.position_ms + elapsed
    if room.current_song_id and room.current_song.duration:
        position = min(position, room.current_song.duration * 1000)
    return min(position, 2147483647)


def change_playback(room, data):
    now = timezone.now()
    action = data["action"]
    position = playback_position(room, now)
    if action == "next" or (action == "play" and not room.current_song_id):
        entry = room.queue.select_related("song").first()
        if entry:
            check_song(entry.song, room_users(room))
            room.current_song = entry.song
            entry.delete()
        else:
            room.current_song = None
        room.playing = bool(room.current_song_id)
        room.position_ms = 0
    else:
        if not room.current_song_id:
            raise ValidationError("No song has been selected.")
        if action != "pause":
            check_song(room.current_song, room_users(room))
        if action == "seek":
            position = data["position_ms"]
            if room.current_song.duration and position > room.current_song.duration * 1000:
                raise ValidationError("Seek position exceeds song duration.")
        else:
            room.playing = action in {"play", "resume"}
        room.position_ms = position
    room.updated_at = now
    changed(room, "current_song", "playing", "position_ms", "updated_at")


def changed(room, *fields):
    room.revision += 1
    room.save(update_fields=[*fields, "revision"])
    notify(room.pk)
