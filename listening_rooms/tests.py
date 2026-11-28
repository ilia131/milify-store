import json
import os

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

from asgiref.sync import async_to_sync
from asgiref.testing import ApplicationCommunicator
from django.contrib.auth import get_user_model
from django.db import close_old_connections
from django.test import TransactionTestCase, override_settings, skipUnlessDBFeature
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from backend.asgi import application
from music.models import Songs
from subscriptions.models import Payment, Subscription, SubscriptionPlan, Wallet

from .models import ListeningRoom

ROOMS = "/api/listening-rooms/"


def user(name):
    return get_user_model().objects.create_user(
        email=f"{name}@example.test", username=name, password="local-test-password",
    )


def client_for(account):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(account).access_token}")
    return client


def activate_fixture(account, plan):
    now = timezone.now()
    return Subscription.objects.create(
        user=account, plan=plan, status="ACTIVE",
        started_at=now - timedelta(minutes=1), expires_at=now + timedelta(days=29),
    )


def plan_for(capacity):
    return SubscriptionPlan.objects.get(listening_capacity=capacity)


@override_settings(
    ALLOWED_HOSTS=["testserver"],
    CHANNEL_LAYERS={"default": (
        {"BACKEND": "channels_redis.core.RedisChannelLayer",
         "CONFIG": {"hosts": [os.environ["MILIFY_TEST_ROOM_REDIS"]]}}
        if "MILIFY_TEST_ROOM_REDIS" in os.environ
        else {"BACKEND": "channels.layers.InMemoryChannelLayer"}
    )},
)
class RoomTests(TransactionTestCase):
    def setUp(self):
        # TransactionTestCase flushes data migrations after each test.
        for capacity, name, price in [(2, "Duo Listening", 100000), (6, "Family Listening", 200000)]:
            SubscriptionPlan.objects.get_or_create(
                listening_capacity=capacity,
                defaults={"name": name, "price": price, "duration_days": 30},
            )
        self.host = user("host")
        self.client = client_for(self.host)

    def make_room(self, seats=2):
        subscription = activate_fixture(self.host, plan_for(seats))
        result = self.client.post(ROOMS)
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(result.data["capacity"], seats)
        return ROOMS + str(result.data["id"]) + "/", subscription

    def invite(self, url, guest):
        response = self.client.post(url + "invitations/", {"user": guest.pk})
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["id"]

    def assert_capacity(self, seats):
        url, _ = self.make_room(seats)
        for index in range(seats):
            guest = user(f"guest{index}")
            invitation = self.invite(url, guest)
            guest_client = client_for(guest)
            self.assertEqual(guest_client.get(ROOMS + "invitations/").data[0]["id"], invitation)
            result = guest_client.post(url + "join/", {"invitation": invitation})
            self.assertEqual(result.status_code, 200 if index < seats - 1 else 400, result.data)
        self.assertEqual(len(self.client.get(url + "participants/").data), seats)
        self.assertEqual(self.client.post(ROOMS).status_code, 400)

    def test_duo_capacity(self):
        self.assert_capacity(2)

    def test_family_capacity(self):
        self.assert_capacity(6)

    def test_no_active_entitlement_or_expired_room(self):
        self.assertEqual(self.client.post(ROOMS).status_code, 403)
        url, subscription = self.make_room()
        subscription.expires_at = timezone.now() - timedelta(seconds=1)
        subscription.save(update_fields=["expires_at"])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url + "playback/", {"action": "play"}).status_code, 404)
        self.assertEqual(self.client.post(ROOMS).status_code, 403)

    def test_pending_purchase_does_not_charge_or_activate(self):
        self.assertEqual(self.client.get("/api/subscriptions/plans/").status_code, 200)
        for seats, price in [(2, "100000"), (6, "200000")]:
            plan = plan_for(seats)
            self.assertEqual(plan.duration_days, 30)
            response = self.client.post("/api/subscriptions/purchase/", {"plan_id": plan.pk})
            self.assertEqual(response.status_code, 202, response.data)
            self.assertEqual(response.data["amount"], price)
            repeated = self.client.post("/api/subscriptions/purchase/", {"plan_id": plan.pk})
            self.assertEqual(repeated.data["payment_id"], response.data["payment_id"])
            payment = Payment.objects.get(pk=response.data["payment_id"])
            self.assertEqual(payment.status, "PENDING")
            self.assertIsNone(payment.paid_at)
            self.assertEqual(payment.subscription.status, "PENDING")
            self.assertIsNone(payment.subscription.started_at)
        self.assertFalse(Wallet.objects.filter(user=self.host).exists())
        self.assertEqual(self.client.post(ROOMS).status_code, 403)

    def test_permissions_invites_and_playback(self):
        url, _ = self.make_room()
        guest, stranger = user("guest"), user("stranger")
        guest_client, stranger_client = client_for(guest), client_for(stranger)
        invitation = self.invite(url, guest)
        self.assertEqual(stranger_client.get(url).status_code, 404)
        self.assertEqual(stranger_client.post(url + "join/", {"invitation": invitation}).status_code, 404)
        self.assertEqual(guest_client.post(url + "join/", {"invitation": invitation}).status_code, 200)
        self.assertEqual(guest_client.post(url + "join/", {"invitation": invitation}).status_code, 404)
        self.assertEqual(guest_client.post(url + "playback/", {"action": "play"}).status_code, 403)
        self.assertEqual(guest_client.post(url + "close/").status_code, 403)
        song = Songs.objects.create(title="Test", track="music/test.mp3", duration=90)
        hidden = Songs.objects.create(title="Hidden", is_published=False, track="music/hidden.mp3")
        self.assertEqual(guest_client.post(url + "queue/add/", {"song": hidden.unique_id}).status_code, 404)
        for _ in range(2):
            response = guest_client.post(url + "queue/add/", {"song": song.unique_id})
            self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(self.client.delete(url + f"queue/{response.data['id']}/").status_code, 204)
        for action in ("play", "pause", "seek", "resume", "next"):
            body = {"action": action}
            if action == "seek":
                body["position_ms"] = 1500
            result = self.client.post(url + "playback/", body)
            self.assertEqual(result.status_code, 200, result.data)
            if action == "play":
                self.assertEqual(result.data["current_song"]["unique_id"], str(song.unique_id))
                self.assertEqual(guest_client.get(url + "track/").status_code, 200)
                self.assertEqual(stranger_client.get(url + "track/").status_code, 404)
            if action == "seek":
                self.assertEqual(result.data["position_ms"], 1500)
            if action == "next":
                self.assertIsNone(result.data["current_song"])
        self.assertEqual(guest_client.post(url + "leave/").status_code, 204)
        self.assertEqual(guest_client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url + "close/").status_code, 204)

    def test_premium_access_is_not_shared(self):
        from artists.models import Artist
        from music.models import TrackArtist
        from subscriptions.models import ArtistSubscriptionTrack

        url, _ = self.make_room()
        song = Songs.objects.create(title="Premium", track="music/premium.mp3")
        artist = Artist.objects.create(user=user("artist"), artistname="Premium Artist")
        TrackArtist.objects.create(track=song, artist=artist)
        ArtistSubscriptionTrack.objects.create(song=song, artist=artist, status="APPROVED")
        self.assertEqual(self.client.post(url + "queue/add/", {"song": song.unique_id}).status_code, 403)

    def test_expired_room_can_be_replaced_after_renewal(self):
        url, old = self.make_room()
        old.expires_at = timezone.now() - timedelta(seconds=1)
        old.save(update_fields=["expires_at"])
        activate_fixture(self.host, plan_for(6))
        response = self.client.post(ROOMS)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["capacity"], 6)
        self.assertEqual(self.client.get(url).status_code, 404)

    @skipUnlessDBFeature("has_select_for_update")
    def test_simultaneous_join_only_one_wins_last_seat(self):
        url, _ = self.make_room()
        entrants = [(account, self.invite(url, account)) for account in [user("a"), user("b")]]
        barrier = Barrier(2)

        def join(pair):
            close_old_connections()
            try:
                account, invitation = pair
                client = client_for(account)
                barrier.wait(timeout=5)
                return client.post(url + "join/", {"invitation": invitation}).status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(join, entrants)), [200, 400])

    def test_websocket_member_snapshot_and_updates(self):
        url, _ = self.make_room()
        room = ListeningRoom.objects.get(host=self.host)
        guest = user("socket_guest")
        invitation = self.invite(url, guest)
        guest_client = client_for(guest)
        self.assertEqual(guest_client.post(url + "join/", {"invitation": invitation}).status_code, 200)
        guest_token = str(RefreshToken.for_user(guest).access_token)
        host_token = str(RefreshToken.for_user(self.host).access_token)
        outsider_token = str(RefreshToken.for_user(user("outsider")).access_token)
        song = Songs.objects.create(title="Live sync", track="music/sync.mp3", duration=90)

        async def connect(token, origin=b"http://testserver"):
            communicator = ApplicationCommunicator(application, {
                "type": "websocket", "path": f"/ws/listening-rooms/{room.pk}/",
                "headers": [(b"origin", origin), (b"authorization", f"Bearer {token}".encode())],
            })
            await communicator.send_input({"type": "websocket.connect"})
            return communicator, await communicator.receive_output(timeout=5)

        async def verify():
            for token, origin in [(outsider_token, b"http://testserver"), (host_token, b"http://untrusted.invalid")]:
                denied, event = await connect(token, origin)
                self.assertEqual(event["type"], "websocket.close")
                await denied.send_input({"type": "websocket.disconnect", "code": 1000})
                await denied.wait()
            socket, event = await connect(host_token)
            self.assertEqual(event["type"], "websocket.accept")
            guest_socket, event = await connect(guest_token)
            self.assertEqual(event["type"], "websocket.accept")
            try:
                initial = json.loads((await socket.receive_output(timeout=5))["text"])
                self.assertEqual(initial["room"]["revision"], 1)
                await guest_socket.receive_output(timeout=5)
                await async_to_sync_rest()
                change = json.loads((await socket.receive_output(timeout=5))["text"])
                self.assertEqual(change["queue"][0]["song"]["unique_id"], str(song.unique_id))
                self.assertEqual(change["room"]["revision"], 2)
                guest_change = json.loads((await guest_socket.receive_output(timeout=5))["text"])
                self.assertEqual(guest_change["room"], change["room"])
                await start_playback()
                for member_socket in (socket, guest_socket):
                    state = json.loads((await member_socket.receive_output(timeout=5))["text"])
                    self.assertTrue(state["room"]["playing"])
                    self.assertEqual(state["room"]["current_song"]["unique_id"], str(song.unique_id))
                await leave_room()
                self.assertEqual((await guest_socket.receive_output(timeout=5))["type"], "websocket.close")
            finally:
                await socket.send_input({"type": "websocket.disconnect", "code": 1000})
                await socket.wait()
                await guest_socket.send_input({"type": "websocket.disconnect", "code": 1000})
                await guest_socket.wait()

        from channels.db import database_sync_to_async

        @database_sync_to_async
        def async_to_sync_rest():
            response = self.client.post(url + "queue/add/", {"song": song.unique_id})
            self.assertEqual(response.status_code, 201, response.data)

        @database_sync_to_async
        def start_playback():
            response = self.client.post(url + "playback/", {"action": "play"})
            self.assertEqual(response.status_code, 200, response.data)

        @database_sync_to_async
        def leave_room():
            self.assertEqual(guest_client.post(url + "leave/").status_code, 204)

        async_to_sync(verify)()
