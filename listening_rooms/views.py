from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from music.models import Songs
from music.serializers import SongPlayerSerializer

from .models import RoomInvitation, RoomParticipant
from .permissions import RoomHostPermission
from .serializers import (
    InvitationSerializer, InviteInput, JoinInput, ParticipantSerializer,
    PlaybackInput, QueueSerializer, RoomSerializer, SongInput,
)
from .services import (
    active_rooms, change_playback, changed, check_song, create_room, lock_user,
    member_room, room_users,
)


@extend_schema_view(create=extend_schema(request=None, responses={201: RoomSerializer}))
class RoomViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = RoomSerializer
    permission_classes = [IsAuthenticated]
    lookup_value_converter = "uuid"

    def get_queryset(self):
        if not self.request.user.is_authenticated:
            return active_rooms().none()
        return active_rooms().filter(participants__user=self.request.user).select_related(
            "subscription", "current_song",
        ).order_by("-updated_at")

    def create(self, request):
        return Response(RoomSerializer(create_room(request.user)).data, status=201)

    def locked_room(self, pk, *, host=False):
        room = member_room(pk, self.request.user, lock=True)
        if host and not RoomHostPermission().has_object_permission(self.request, self, room):
            raise PermissionDenied(RoomHostPermission.message)
        return room

    @staticmethod
    def validated(serializer_class, request):
        serializer = serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    @extend_schema(responses=InvitationSerializer(many=True))
    @action(detail=False, url_path="invitations")
    def received_invitations(self, request):
        invitations = RoomInvitation.objects.filter(
            invitee=request.user, room__in=active_rooms(),
            accepted_at__isnull=True, expires_at__gt=timezone.now(),
        ).order_by("expires_at")
        return Response(InvitationSerializer(invitations, many=True).data)

    @extend_schema(request=InviteInput, responses={201: InvitationSerializer})
    @action(detail=True, methods=["post"])
    @transaction.atomic
    def invitations(self, request, pk=None):
        room = self.locked_room(pk, host=True)
        user_id = self.validated(InviteInput, request)["user"]
        invitee = get_object_or_404(get_user_model(), pk=user_id, is_active=True)
        if room.participants.filter(user=invitee).exists():
            raise ValidationError("User is already a participant.")
        invitation = room.invitations.filter(
            invitee=invitee, accepted_at__isnull=True, expires_at__gt=timezone.now(),
        ).first()
        if invitation:
            return Response(InvitationSerializer(invitation).data)
        invitation = room.invitations.create(
            invitee=invitee, expires_at=min(room.subscription.expires_at, timezone.now() + timedelta(hours=24)),
        )
        return Response(InvitationSerializer(invitation).data, status=201)

    @extend_schema(request=JoinInput, responses=RoomSerializer)
    @action(detail=True, methods=["post"])
    @transaction.atomic
    def join(self, request, pk=None):
        invitation_id = self.validated(JoinInput, request)["invitation"]
        lock_user(request.user)
        room = get_object_or_404(active_rooms().select_for_update(of=("self",)), pk=pk)
        invitation = get_object_or_404(
            room.invitations, pk=invitation_id, invitee=request.user,
            accepted_at__isnull=True, expires_at__gt=timezone.now(),
        )
        if active_rooms().filter(participants__user=request.user).exists():
            raise ValidationError("Leave your active room first.")
        if room.participants.count() >= room.capacity:
            raise ValidationError("Room is full.")
        if room.current_song_id:
            check_song(room.current_song, [request.user])
        RoomParticipant.objects.create(room=room, user=request.user)
        invitation.accepted_at = timezone.now()
        invitation.save(update_fields=["accepted_at"])
        changed(room)
        return Response(RoomSerializer(room).data)

    @extend_schema(request=None, responses={204: None})
    @action(detail=True, methods=["post"])
    @transaction.atomic
    def leave(self, request, pk=None):
        room = self.locked_room(pk)
        if room.host_id == request.user.pk:
            raise ValidationError("Close the room to leave as host.")
        room.participants.filter(user=request.user).delete()
        changed(room)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(request=None, responses={204: None})
    @action(detail=True, methods=["post"])
    @transaction.atomic
    def close(self, request, pk=None):
        room = self.locked_room(pk, host=True)
        room.closed_at = timezone.now()
        room.playing = False
        changed(room, "closed_at", "playing")
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(responses=ParticipantSerializer(many=True))
    @action(detail=True)
    def participants(self, request, pk=None):
        room = self.get_object()
        return Response(ParticipantSerializer(room.participants.order_by("joined_at"), many=True).data)

    @extend_schema(responses=QueueSerializer(many=True))
    @action(detail=True)
    def queue(self, request, pk=None):
        room = self.get_object()
        return Response(QueueSerializer(room.queue.select_related("song"), many=True).data)

    @extend_schema(request=SongInput, responses={201: QueueSerializer})
    @action(detail=True, methods=["post"], url_path="queue/add")
    @transaction.atomic
    def add_song(self, request, pk=None):
        room = self.locked_room(pk)
        song_id = self.validated(SongInput, request)["song"]
        song = get_object_or_404(Songs, unique_id=song_id, is_published=True)
        check_song(song, room_users(room))
        if room.queue.count() >= 100:
            raise ValidationError("Queue limit reached.")
        item = room.queue.create(song=song, added_by=request.user)
        changed(room)
        return Response(QueueSerializer(item).data, status=201)

    @extend_schema(responses={204: None})
    @action(detail=True, methods=["delete"], url_path="queue/<int:item>")
    @transaction.atomic
    def remove_song(self, request, pk=None, item=None):
        room = self.locked_room(pk)
        entry = get_object_or_404(room.queue, pk=item)
        if room.host_id != request.user.pk and entry.added_by_id != request.user.pk:
            raise PermissionDenied("Only the host or the contributor can remove this song.")
        entry.delete()
        changed(room)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(responses=SongPlayerSerializer)
    @action(detail=True)
    def track(self, request, pk=None):
        room = self.get_object()
        song = room.current_song
        check_song(song, [request.user])
        return Response(SongPlayerSerializer(song, context={"request": request}).data)

    @extend_schema(request=PlaybackInput, responses=RoomSerializer)
    @action(detail=True, methods=["post"])
    @transaction.atomic
    def playback(self, request, pk=None):
        room = self.locked_room(pk, host=True)
        change_playback(room, self.validated(PlaybackInput, request))
        return Response(RoomSerializer(room).data)
