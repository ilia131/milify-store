from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from artists.models import Artist
from .models import Album, Songs, TrackArtist


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class ArtistWorkspaceTests(APITestCase):
    root = "/api/artist/workspace/"

    def setUp(self):
        def artist(name):
            user = get_user_model().objects.create_user(email=name + "@example.test", username=name)
            return Artist.objects.create(user=user, artistname=name)
        self.artist = artist("workspace-owner")
        self.other = artist("workspace-other")
        self.client.force_authenticate(self.artist.user)

    def test_album_and_short_reject_foreign_song(self):
        song = Songs.objects.create(title="Foreign Track")
        TrackArtist.objects.create(track=song, artist=self.other, role="main")
        response = self.client.post(self.root + "albums/", {"title": "New record", "tracks": [song.pk]}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Album.objects.filter(artist=self.artist).exists())
        response = self.client.post(self.root + "shorts/", {
            "song": song.pk, "media": SimpleUploadedFile("test.mp4", b"\0\0\0\x14ftypisom", "video/mp4"),
        }, format="multipart")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.get(self.root + f"songs/{song.pk}/").status_code, 404)

    def test_song_upload_and_album_sequence_from_multipart(self):
        album = Album.objects.create(title="Published by owner", artist=self.artist)
        ids = []
        for title in ("First", "Second"):
            response = self.client.post(self.root + "songs/", {
                "title": title, "album": album.pk,
                "media": SimpleUploadedFile("test.mp3", b"ID3\x04\x00\x00\x00\x00\x00\x00", "audio/mpeg"),
                "features[0]": self.other.pk, "features_included": "1",
            }, format="multipart")
            self.assertEqual(response.status_code, 201, response.data)
            self.assertFalse(response.data["published"])
            ids.append(response.data["id"])
        edit = self.client.patch(self.root + f"albums/{album.pk}/", {
            "tracks[0]": ids[1], "tracks[1]": ids[0], "tracks_included": "1",
        }, format="multipart")
        self.assertEqual(edit.status_code, 200, edit.data)
        self.assertEqual(list(album.tracks.order_by("track_number").values_list("pk", flat=True)), ids[::-1])
        clear = self.client.patch(self.root + f"albums/{album.pk}/", {"tracks_included": "1"}, format="multipart")
        self.assertEqual(clear.status_code, 200, clear.data)
        self.assertFalse(album.tracks.exists())
