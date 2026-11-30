from uuid import uuid4

from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from artists.models import Artist
from live_events.services import audit
from .models import Album, ShortVideo, Songs, TrackArtist


def artist_for(request):
    artist = getattr(request.user, "artist_profile", None)
    if artist is None:
        raise PermissionDenied("حساب هنرمند لازم است.")
    return artist


def owned_songs(artist):
    return Songs.objects.filter(trackartist__artist=artist, trackartist__role="main")


class WorkspacePage(PageNumberPagination):
    page_size = 24


def media_url(request, media):
    return request.build_absolute_uri(media.url) if media else None


def option(request, kind, obj):
    if kind == "albums":
        return {"id": obj.pk, "title": obj.title, "image": media_url(request, obj.cover),
                "description": obj.description, "published": obj.is_published}
    if kind == "songs":
        return {"id": obj.pk, "title": obj.title, "image": media_url(request, obj.image),
                "description": obj.description, "published": obj.is_published, "duration": obj.duration,
                "album": {"id": obj.album_id, "title": obj.album.title, "image": media_url(request, obj.album.cover)} if obj.album_id else None}
    if kind == "shorts":
        return {"id": obj.pk, "title": obj.caption or "ویدئوی کوتاه", "description": obj.caption,
                "image": media_url(request, obj.thumbnail),
                "song": option(request, "songs", obj.audio_track) if obj.audio_track_id else None}
    return {"id": obj.pk, "title": obj.artistname, "image": media_url(request, obj.profile_pic)}


CREDIT_ROLES = {'features': 'feature', 'producers': 'producer', 'vocalists': 'vocalist', 'composers': 'composer', 'lyricists': 'lyricist', 'arrangers': 'arranger', 'musicians': 'musician'}


class CatalogInput(serializers.Serializer):
    title = serializers.CharField(max_length=200, required=False, allow_blank=True)
    description = serializers.CharField(max_length=4000, required=False, allow_blank=True)
    image = serializers.ImageField(required=False)
    media = serializers.FileField(required=False)
    album = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    song = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    tracks = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False, max_length=100)
    features = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False, max_length=20)
    producers = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False, max_length=20)
    vocalists = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False, max_length=20)
    composers = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False, max_length=20)
    lyricists = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False, max_length=20)
    arrangers = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False, max_length=20)
    musicians = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False, max_length=20)

    def validate_image(self, value):
        if value.size > 8 * 1024 * 1024 or value.image.format not in {"PNG", "JPEG", "WEBP"} or max(value.image.size) > 4096:
            raise serializers.ValidationError("تصویر معتبر PNG، JPEG یا WebP لازم است.")
        return value


def validate_media(value, kind):
    header = value.read(12)
    value.seek(0)
    extension = None
    if kind == "songs":
        if header[:4] == b"RIFF" and header[8:12] == b"WAVE":
            extension = "wav"
        elif header.startswith(b"ID3") or (len(header) >= 2 and header[0] == 255 and header[1] & 224 == 224):
            extension = "mp3"
    elif header[4:8] == b"ftyp":
        extension = "mp4"
    if extension is None or value.size > 50 * 1024 * 1024:
        raise serializers.ValidationError("فایل صوتی MP3/WAV یا ویدئوی MP4 معتبر با حداکثر حجم ۵۰ مگابایت لازم است.")
    value.name = f"{uuid4().hex}.{extension}"


def owned(kind, artist):
    if kind == "albums":
        return Album.objects.filter(artist=artist)
    if kind == "songs":
        return owned_songs(artist).select_related("album")
    return ShortVideo.objects.filter(main_artist=artist).select_related("audio_track__album")


def relation(query, pk):
    if pk is None:
        return None
    value = query.filter(pk=pk).first()
    if value is None:
        raise serializers.ValidationError("گزینهٔ انتخاب‌شده برای این حساب قابل استفاده نیست.")
    return value


def unique(values):
    if len(set(values)) != len(values):
        raise serializers.ValidationError("انتخاب تکراری مجاز نیست.")
    return values


def collaborators(artist, obj, data):
    roles = CREDIT_ROLES
    desired = {}
    for field, role in roles.items():
        if field in data:
            desired.update({pk: role for pk in unique(data[field])})
    if len(desired) != sum(len(data[field]) for field in roles if field in data):
        raise serializers.ValidationError("یک همکار را در دو نقش ثبت نکنید.")
    if artist.pk in desired or Artist.objects.filter(pk__in=desired).count() != len(desired):
        raise serializers.ValidationError("هنرمند همکار معتبر نیست.")
    supplied = [role for field, role in roles.items() if field in data]
    if supplied:
        TrackArtist.objects.filter(track=obj, role__in=supplied).delete()
        for pk, role in desired.items():
            if TrackArtist.objects.filter(track=obj, artist_id=pk).exists():
                raise serializers.ValidationError("همکار در نقش دیگری ثبت شده است.")
            TrackArtist.objects.create(track=obj, artist_id=pk, role=role)


@transaction.atomic
def write_catalog(request, artist, kind, pk=None):
    form = CatalogInput(data=request.data)
    form.is_valid(raise_exception=True)
    data = form.validated_data
    for field in ("tracks", *CREDIT_ROLES):
        if field not in data and request.data.get(field + "_included") == "1":
            data[field] = []
    obj = None
    if pk is not None:
        obj = get_object_or_404(owned(kind, artist).select_for_update(of=("self",)), pk=pk)
    elif kind == "albums":
        obj = Album(artist=artist, is_published=False)
    elif kind == "songs":
        obj = Songs(is_published=False)
    else:
        obj = ShortVideo(user=request.user, main_artist=artist)
    title = data.get("title", "").strip()
    if kind != "shorts" and pk is None and not title:
        raise serializers.ValidationError({"title": "نام لازم است."})
    if kind in {"songs", "shorts"} and pk is None and "media" not in data:
        raise serializers.ValidationError({"media": "فایل لازم است."})
    if "media" in data and kind != "albums":
        validate_media(data["media"], kind)
        setattr(obj, "track" if kind == "songs" else "video", data["media"])
    if kind == "shorts":
        if "description" in data:
            obj.caption = data["description"]
        if "song" in data:
            obj.audio_track = relation(owned_songs(artist), data["song"])
        if "image" in data:
            obj.thumbnail = data["image"]
    else:
        if title:
            obj.title = title
        if "description" in data:
            obj.description = data["description"]
        if "image" in data:
            setattr(obj, "cover" if kind == "albums" else "image", data["image"])
        if kind == "songs" and "album" in data:
            obj.album = relation(Album.objects.filter(artist=artist), data["album"])
    obj.save()
    if kind == "songs":
        if pk is None:
            TrackArtist.objects.create(track=obj, artist=artist, role="main")
        collaborators(artist, obj, data)
    if kind == "albums" and "tracks" in data:
        ids = unique(data["tracks"])
        choices = owned_songs(artist)
        found = {song.pk: song for song in choices.filter(pk__in=ids).filter(
            Q(album__isnull=True) | Q(album__artist=artist)
        ).select_for_update(of=("self",)).order_by("pk")}
        if len(found) != len(ids):
            raise serializers.ValidationError({"tracks": "یکی از آهنگ‌ها متعلق به این حساب نیست."})
        choices.filter(album=obj).exclude(pk__in=ids).update(album=None, track_number=None)
        for number, song_id in enumerate(ids, 1):
            song = found[song_id]
            song.album, song.track_number = obj, number
        Songs.objects.bulk_update(found.values(), ["album", "track_number"])
    audit(request.user, "artist_catalog_" + ("create" if pk is None else "update"), obj)
    return obj


@api_view(["GET", "POST", "PATCH"])
@permission_classes([IsAuthenticated])
def artist_catalog(request, kind, pk=None):
    artist = artist_for(request)
    if kind not in {"albums", "songs", "shorts", "collaborators"}:
        return Response(status=404)
    if request.method != "GET":
        if kind == "collaborators" or (request.method == "PATCH") != (pk is not None):
            return Response(status=405)
        obj = write_catalog(request, artist, kind, pk)
        return Response(option(request, kind, obj), status=201 if pk is None else 200)
    query = Artist.objects.exclude(pk=artist.pk) if kind == "collaborators" else owned(kind, artist)
    if pk is not None:
        obj = get_object_or_404(query, pk=pk)
        data = option(request, kind, obj)
        if kind == "albums":
            data["tracks"] = [option(request, "songs", song) for song in owned_songs(artist).filter(album=obj).select_related("album").order_by("track_number", "pk")]
        if kind == "songs":
            credits = list(TrackArtist.objects.filter(track=obj, role__in=CREDIT_ROLES.values()).select_related("artist"))
            for field, role in CREDIT_ROLES.items():
                data[field] = [option(request, "collaborators", row.artist) for row in credits if row.role == role]
        return Response(data)
    term = request.query_params.get("q", "").strip()[:100]
    field = {"shorts": "caption", "collaborators": "artistname"}.get(kind, "title")
    if term:
        query = query.filter(**{field + "__icontains": term})
    pager = WorkspacePage()
    page = pager.paginate_queryset(query.order_by("-pk"), request)
    return pager.get_paginated_response([option(request, kind, obj) for obj in page])
