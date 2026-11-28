import asyncio
from contextlib import suppress
from http.cookies import CookieError, SimpleCookie

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import APIException
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import TokenError

from .serializers import ParticipantSerializer, QueueSerializer, RoomSerializer
from .services import check_song, group_name, member_room


class RoomConsumer(AsyncJsonWebsocketConsumer):
    @database_sync_to_async
    def snapshot(self):
        auth = JWTAuthentication()
        try:
            token = auth.get_validated_token(self.raw_token)
            user = auth.get_user(token)
            room = member_room(self.room_id, user)
            room_data = dict(RoomSerializer(room).data)
            if room.current_song_id:
                try:
                    check_song(room.current_song, [user])
                except APIException:
                    room_data.update(current_song=None, playing=False, position_ms=0)
            return {
                "type": "room.state",
                "server_time": timezone.now().isoformat(),
                "room": room_data,
                "participants": ParticipantSerializer(room.participants.all(), many=True).data,
                "queue": QueueSerializer(room.queue.select_related("song"), many=True).data,
            }
        except (APIException, TokenError):
            return None

    async def connect(self):
        self.room_id = self.scope["url_route"]["kwargs"]["room_id"]
        self.group = group_name(self.room_id)
        headers = dict(self.scope["headers"])
        authorization = headers.get(b"authorization", b"").split()
        cookie = SimpleCookie()
        try:
            cookie.load(headers.get(b"cookie", b"").decode("latin-1"))
        except CookieError:
            await self.close(code=4401)
            return
        access = cookie.get(settings.AUTH_COOKIE)
        self.raw_token = (
            authorization[1] if len(authorization) == 2 and authorization[0].lower() == b"bearer" else
            access.value.encode() if not authorization and access else b""
        )
        if not self.raw_token or not await self.snapshot():
            await self.close(code=4403)
            return
        await self.channel_layer.group_add(self.group, self.channel_name)
        self.joined_group = True
        data = await self.snapshot()
        if data is None:
            await self.close(code=4403)
            return
        await self.accept()
        await self.send_json(data)
        self.watchdog = asyncio.create_task(self.watch_membership())

    async def watch_membership(self):
        while True:
            await asyncio.sleep(15)
            if not await self.send_state():
                return

    async def send_state(self):
        data = await self.snapshot()
        if data is None:
            await self.close(code=4403)
            return False
        await self.send_json(data)
        return True

    async def room_changed(self, event):
        await self.send_state()

    async def receive_json(self, content, **kwargs):
        if isinstance(content, dict) and content.get("type") == "sync":
            await self.send_state()
        else:
            await self.send_json({"type": "error", "detail": "Use REST for room changes."})

    async def disconnect(self, code):
        watchdog = getattr(self, "watchdog", None)
        if watchdog:
            watchdog.cancel()
            with suppress(asyncio.CancelledError):
                await watchdog
        if getattr(self, "joined_group", False):
            await self.channel_layer.group_discard(self.group, self.channel_name)
