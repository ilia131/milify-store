from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from artists.models import Artist
from .models import Broadcast


class BroadcastTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.owner = users.create_user(email="live@example.test", username="host")
        self.viewer = users.create_user(email="viewer@example.test", username="listener")
        self.artist = Artist.objects.create(user=self.owner, artistname="Host")
        self.client = APIClient()
        self.path = "/api/broadcasts/"
        self.data = {"title": "Live set", "category": "DJ"}

    def create(self, **extra):
        self.client.force_authenticate(self.owner)
        response = self.client.post(self.path, dict(self.data, **extra))
        self.assertEqual(response.status_code, 201, response.data)
        return self.path + str(response.data["id"]) + "/"

    def test_artist_access(self):
        self.assertIn(self.client.post(self.path, self.data).status_code, (401, 403))
        self.client.force_authenticate(self.viewer)
        self.assertEqual(self.client.post(self.path, self.data).status_code, 403)

    def test_visibility_and_ownership(self):
        public = self.create()
        private = self.create(public=False)
        self.client.force_authenticate(self.viewer)
        self.assertEqual(self.client.get(self.path).data["count"], 1)
        self.assertEqual(self.client.get(private).status_code, 404)
        self.assertEqual(self.client.patch(public, self.data).status_code, 403)
        self.assertEqual(self.client.post(public + "rotate-key/").status_code, 403)

    def test_lifecycle_and_key_rotation(self):
        path = self.create()
        key = self.client.post(path + "rotate-key/").data["key"]
        new = self.client.post(path + "rotate-key/").data["key"]
        self.assertNotEqual(key, new)
        self.assertNotIn("key_digest", self.client.get(path).data)
        self.assertEqual(self.client.post(path + "start/").data["status"], "preparing")
        payload = {"path": path.split("/")[-2], "action": "publish"}
        check = "/api/broadcast-media-auth/"
        self.assertEqual(self.client.post(check, dict(payload, password=key)).status_code, 403)
        self.assertEqual(self.client.post(check, dict(payload, password=new)).status_code, 204)
        self.assertEqual(self.client.post(path + "end/").data["status"], "ended")
        self.assertEqual(self.client.post(check, dict(payload, password=new)).status_code, 403)
        self.assertEqual(self.client.post(path + "start/").status_code, 400)

    def test_chat_and_moderation(self):
        path = self.create()
        self.client.force_authenticate(self.viewer)
        self.assertEqual(self.client.post(path + "chat/", {"text":"hello"}).status_code, 400)
        Broadcast.objects.update(status="live")
        self.assertEqual(self.client.post(path + "chat/", {"text":"hello"}).data[-1]["text"], "hello")
        self.assertEqual(self.client.post(path + "moderate/", {"username":"listener","mode":"ban"}).status_code, 403)
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.post(path + "moderate/", {"username":"listener","mode":"ban"}).status_code, 204)
        self.client.force_authenticate(self.viewer)
        self.assertEqual(self.client.post(path + "chat/", {"text":"again"}).status_code, 403)

    def test_verified_media_events_statistics_and_notification(self):
        from unittest.mock import patch
        from uuid import uuid4
        from accounts.models import UserNotification
        from artists.models import FollowArtist
        path = self.create()
        self.client.post(path + "start/")
        stream = path.split("/")[-2]
        FollowArtist.objects.create(user=self.viewer, artist=self.artist)
        hook = "/api/broadcast-media-event/"
        with patch.dict("os.environ", {"LIVE_MEDIA_HOOK_TOKEN": "t" * 40}):
            body = {"event": "ready", "path": stream, "connection": str(uuid4())}
            self.assertEqual(self.client.post(hook, body).status_code, 403)
            auth = {"HTTP_AUTHORIZATION": "Bearer " + "t" * 40}
            self.client.post(hook, body, **auth)
            self.client.post(hook, body, **auth)
            self.assertEqual(UserNotification.objects.filter(user=self.viewer).count(), 1)
            view = dict(body, event="read", connection=str(uuid4()))
            for _ in range(2):
                self.client.post(hook, view, **auth)
            data = self.client.get(path).data
            self.assertEqual((data["viewers"], data["total_views"], data["peak_viewers"]), (1,1,1))
            self.client.post(hook, dict(view, event="unread"), **auth)
            self.client.post(hook, dict(body, event="offline"), **auth)
            self.assertEqual(self.client.get(path).data["status"], "ended")

    def test_websocket_visibility_and_invalidation(self):
        from asgiref.sync import async_to_sync
        from channels.layers import get_channel_layer
        from channels.routing import URLRouter
        from channels.testing import WebsocketCommunicator
        from django.urls import path as route
        from .consumers import BroadcastChatConsumer

        public = self.create().split("/")[-2]
        private = self.create(public=False).split("/")[-2]

        async def exercise():
            app = URLRouter([route("ws/broadcasts/<uuid:stream_id>/", BroadcastChatConsumer.as_asgi())])
            rejected = WebsocketCommunicator(app, f"/ws/broadcasts/{private}/")
            self.assertEqual(await rejected.connect(), (False, 4404))
            await rejected.disconnect()
            viewer = WebsocketCommunicator(app, f"/ws/broadcasts/{public}/")
            connected, _ = await viewer.connect()
            self.assertTrue(connected)
            await get_channel_layer().group_send(f"broadcast.{public}", {"type": "chat.changed"})
            self.assertEqual(await viewer.receive_json_from(), {"type": "chat.changed"})
            await viewer.disconnect()

        async_to_sync(exercise)()

    def test_listener_cannot_control_broadcast(self):
        path = self.create()
        self.client.force_authenticate(self.viewer)
        for action in ("start/", "end/", "rotate-key/"):
            self.assertEqual(self.client.post(path + action).status_code, 403)

    def test_cookie_login_refresh_logout_and_role(self):
        from django.conf import settings
        from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken

        self.owner.set_password("local-test-password")
        self.owner.save(update_fields=["password"])
        client = APIClient(enforce_csrf_checks=True)
        session = "/api/live/session/"
        login = "/api/live/login/"
        credentials = {"email": self.owner.email, "password": "local-test-password"}
        self.assertFalse(client.get(session).data["authenticated"])
        self.assertEqual(client.post(login, credentials).status_code, 403)
        csrf = client.get(session).data["csrf"]
        response = client.post(login, credentials, HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data, {"authenticated": True})
        self.assertTrue(response.cookies[settings.AUTH_COOKIE]["httponly"])
        self.assertTrue(client.get(session).data["user"]["can_broadcast"])
        client.cookies.pop(settings.AUTH_COOKIE)
        self.assertFalse(client.get(session).data["authenticated"])
        refresh = client.post("/api/live/refresh/", {}, HTTP_X_CSRFTOKEN=client.get(session).data["csrf"])
        self.assertEqual(refresh.status_code, 200, refresh.data)
        self.assertEqual(refresh.data, {"authenticated": True})
        self.assertTrue(client.get(session).data["authenticated"])
        token = client.cookies["refresh"].value
        self.assertEqual(client.post("/api/logout/", HTTP_X_CSRFTOKEN=client.get(session).data["csrf"]).status_code, 204)
        self.assertFalse(client.get(session).data["authenticated"])
        self.assertTrue(BlacklistedToken.objects.filter(token__user=self.owner).exists())
        client.cookies["refresh"] = token
        self.assertEqual(client.post("/api/live/refresh/", {}, HTTP_X_CSRFTOKEN=client.get(session).data["csrf"]).status_code, 401)

    def test_second_artist_cannot_manage_another_broadcast(self):
        path = self.create()
        Artist.objects.create(user=self.viewer, artistname="Other host")
        self.client.force_authenticate(self.viewer)
        for action in ("start/", "end/", "rotate-key/"):
            self.assertEqual(self.client.post(path + action).status_code, 403)
        self.assertEqual(self.client.patch(path, {"title": "Changed"}).status_code, 403)
