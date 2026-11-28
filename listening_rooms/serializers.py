from rest_framework import serializers

from music.models import Songs

from .models import ListeningRoom, RoomInvitation, RoomParticipant, RoomQueue


class SongSummary(serializers.ModelSerializer):
    class Meta:
        model = Songs
        fields = ["unique_id", "title", "duration", "image"]


class ParticipantSerializer(serializers.ModelSerializer):
    class Meta:
        model = RoomParticipant
        fields = ["user", "joined_at"]


class QueueSerializer(serializers.ModelSerializer):
    song = SongSummary()

    class Meta:
        model = RoomQueue
        fields = ["id", "song", "added_by"]


class RoomSerializer(serializers.ModelSerializer):
    current_song = SongSummary()
    expires_at = serializers.DateTimeField(source="subscription.expires_at")

    class Meta:
        model = ListeningRoom
        fields = [
            "id", "host", "capacity", "current_song", "playing", "position_ms",
            "updated_at", "revision", "closed_at", "expires_at",
        ]


class InvitationSerializer(serializers.ModelSerializer):
    class Meta:
        model = RoomInvitation
        fields = ["id", "room", "invitee", "expires_at", "accepted_at"]


class InviteInput(serializers.Serializer):
    user = serializers.IntegerField(min_value=1)


class JoinInput(serializers.Serializer):
    invitation = serializers.UUIDField()


class SongInput(serializers.Serializer):
    song = serializers.UUIDField()


class PlaybackInput(serializers.Serializer):
    action = serializers.ChoiceField(choices=["play", "pause", "resume", "seek", "next"])
    position_ms = serializers.IntegerField(min_value=0, max_value=2147483647, required=False)

    def validate(self, attrs):
        if ("position_ms" in attrs) != (attrs["action"] == "seek"):
            raise serializers.ValidationError("position_ms is required only for seek.")
        return attrs
