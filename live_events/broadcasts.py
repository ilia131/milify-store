from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import BasePermission, IsAuthenticatedOrReadOnly, SAFE_METHODS
from rest_framework.response import Response

from .access import broadcast_artist
from .models import Broadcast
from .views import Pagination


class BroadcastOwner(BasePermission):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or broadcast_artist(request.user) is not None

    def has_object_permission(self, request, view, obj):
        return request.method in SAFE_METHODS or obj.artist.user_id == request.user.pk


class BroadcastSerializer(serializers.ModelSerializer):
    public = serializers.BooleanField(default=True)
    viewers = serializers.IntegerField(read_only=True)
    followers = serializers.IntegerField(read_only=True)
    artist_photo = serializers.ImageField(source="artist.profile_pic", read_only=True)
    artist_bio = serializers.CharField(source="artist.bio", read_only=True)
    artist_name = serializers.CharField(source="artist.artistname", read_only=True)
    artist_uuid = serializers.UUIDField(source="artist.uuid", read_only=True)

    class Meta:
        model = Broadcast
        fields = ("id", "artist_name", "artist_uuid", "artist_photo", "artist_bio", "followers", "title", "description", "category",
                  "thumbnail", "public", "viewers", "peak_viewers", "total_views", "started_at", "status", "created_at", "ended_at")
        read_only_fields = ("id", "peak_viewers", "total_views", "started_at", "status", "created_at", "ended_at")

    def validate_thumbnail(self, image):
        if image.size > 5 * 1024 * 1024 or image.image.format not in {"JPEG", "PNG", "WEBP"}:
            raise ValidationError("Use JPEG, PNG or WebP up to 5 MB.")
        return image


class BroadcastViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.RetrieveModelMixin,
                       mixins.UpdateModelMixin, viewsets.GenericViewSet):
    permission_classes = (IsAuthenticatedOrReadOnly, BroadcastOwner)
    serializer_class = BroadcastSerializer
    pagination_class = Pagination
    lookup_value_converter = "uuid"

    def get_queryset(self):
        query = Broadcast.objects.annotate(viewers=Count("view_sessions", filter=Q(view_sessions__active=True), distinct=True), followers=Count("artist__followers", distinct=True)).select_related("artist").order_by("-created_at", "pk")
        user = self.request.user
        visible = Q(public=True)
        if user.is_authenticated:
            visible |= Q(artist__user=user)
        query = query.filter(visible)
        for field in ("category", "status"):
            if value := self.request.query_params.get(field):
                query = query.filter(**{field: value})
        return query

    def perform_create(self, serializer):
        artist = broadcast_artist(self.request.user)
        if artist is None:
            raise PermissionDenied()
        serializer.save(artist=artist)

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        Broadcast.objects.select_for_update().get(pk=self.get_object().pk)
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def transition(self, target, allowed):
        broadcast = Broadcast.objects.select_for_update().get(pk=self.get_object().pk)
        if broadcast.status != target:
            if broadcast.status not in allowed:
                raise ValidationError("Invalid broadcast transition.")
            broadcast.status = target
            if target == Broadcast.Status.ENDED:
                broadcast.ended_at = timezone.now()
                broadcast.view_sessions.update(active=False)
            broadcast.save(update_fields=["status", "ended_at"])
        return Response(self.get_serializer(broadcast).data)

    @action(detail=True, methods=["post"])
    def start(self, request, **kwargs):
        return self.transition(Broadcast.Status.PREPARING, {Broadcast.Status.OFFLINE})

    @action(detail=True, methods=["post"])
    def end(self, request, **kwargs):
        return self.transition(Broadcast.Status.ENDED, {Broadcast.Status.PREPARING, Broadcast.Status.LIVE})

    @action(detail=True, methods=["post"], url_path="rotate-key")
    @transaction.atomic
    def rotate_key(self, request, **kwargs):
        import secrets
        from django.contrib.auth.hashers import make_password

        broadcast = Broadcast.objects.select_for_update().get(pk=self.get_object().pk)
        if broadcast.status in {Broadcast.Status.LIVE, Broadcast.Status.ENDED}:
            raise ValidationError("Rotate before connecting.")
        key = secrets.token_urlsafe(32)
        broadcast.key_digest = make_password(key)
        broadcast.save(update_fields=["key_digest"])
        return Response({"key": key}, headers={"Cache-Control": "no-store"})

    @action(detail=True, methods=["get", "post"], permission_classes=[IsAuthenticatedOrReadOnly])
    def chat(self, request, **kwargs):
        from django.core.cache import cache
        from .models import BroadcastRestriction

        broadcast = self.get_object()
        if request.method == "POST":
            if broadcast.status != Broadcast.Status.LIVE:
                raise ValidationError("Chat opens during broadcasts.")
            blocked = BroadcastRestriction.objects.filter(broadcast=broadcast, user=request.user)
            if blocked.filter(Q(expires__isnull=True) | Q(expires__gt=timezone.now())).exists():
                raise PermissionDenied()
            text = request.data.get("text")
            if not isinstance(text, str) or not 1 <= len(text.strip()) <= 500:
                raise ValidationError("Invalid message.")
            if not cache.add(f"broadcast-chat:{request.user.pk}", 1, timeout=3):
                from rest_framework.exceptions import Throttled
                raise Throttled(wait=3)
            broadcast.messages.create(user=request.user, text=text.strip())
            if broadcast.public:
                from asgiref.sync import async_to_sync
                from channels.layers import get_channel_layer
                transaction.on_commit(lambda: async_to_sync(get_channel_layer().group_send)(
                    f"broadcast.{broadcast.pk}", {"type": "chat.changed"}), robust=True)
        rows = broadcast.messages.select_related("user").order_by("-pk")[:60]
        return Response([{"name": m.user.username, "text": m.text, "time": m.created.isoformat()} for m in reversed(list(rows))])

    @action(detail=True, methods=["post"])
    def moderate(self, request, **kwargs):
        from datetime import timedelta
        from .models import BroadcastRestriction

        broadcast = self.get_object()
        name = request.data.get("username")
        message = broadcast.messages.filter(user__username=name).first()
        if not message:
            raise ValidationError("Unknown participant.")
        mode = request.data.get("mode")
        if mode not in {"ban", "mute", "restore"}:
            raise ValidationError("Unknown action.")
        records = BroadcastRestriction.objects.filter(broadcast=broadcast, user=message.user)
        if mode == "restore":
            records.delete()
        else:
            BroadcastRestriction.objects.update_or_create(broadcast=broadcast, user=message.user,
                defaults={"expires": timezone.now() + timedelta(minutes=10) if mode == "mute" else None})
        return Response(status=204)
