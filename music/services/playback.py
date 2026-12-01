from django.urls import reverse

from subscriptions.access import song_subscription_access


def playable_track_url(song, request, access=None):
    if not song.track:
        return None

    if access is None:
        access = song_subscription_access(song, getattr(request, "user", None))

    if not access["can_play"]:
        return None

    path = reverse("song-stream", kwargs={"unique_id": song.unique_id})
    return request.build_absolute_uri(path) if request else path
