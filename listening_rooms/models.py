import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class ListeningRoom(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    host = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    subscription = models.ForeignKey("subscriptions.Subscription", on_delete=models.PROTECT)
    capacity = models.PositiveSmallIntegerField()
    current_song = models.ForeignKey("music.Songs", null=True, on_delete=models.SET_NULL)
    playing = models.BooleanField(default=False)
    position_ms = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(default=timezone.now)
    revision = models.PositiveBigIntegerField(default=0)
    closed_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["host"], condition=Q(closed_at__isnull=True), name="one_open_room_per_host"),
            models.UniqueConstraint(fields=["subscription"], condition=Q(closed_at__isnull=True), name="one_open_room_per_subscription"),
        ]


class RoomParticipant(models.Model):
    room = models.ForeignKey(ListeningRoom, related_name="participants", on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["room", "user"], name="unique_room_participant")]


class RoomQueue(models.Model):
    room = models.ForeignKey(ListeningRoom, related_name="queue", on_delete=models.CASCADE)
    song = models.ForeignKey("music.Songs", on_delete=models.CASCADE)
    added_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["id"]


class RoomInvitation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    room = models.ForeignKey(ListeningRoom, related_name="invitations", on_delete=models.CASCADE)
    invitee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True)
