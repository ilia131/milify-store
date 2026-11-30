from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .models import Broadcast


class BroadcastChatConsumer(AsyncJsonWebsocketConsumer):
    """Public change notifications. Message bodies always pass REST visibility checks."""
    async def connect(self):
        stream = self.scope["url_route"]["kwargs"]["stream_id"]
        if not await database_sync_to_async(Broadcast.objects.filter(pk=stream, public=True).exists)():
            await self.close(code=4404)
            return
        self.group = f"broadcast.{stream}"
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if hasattr(self, "group"):
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        await self.close(code=4405)

    async def chat_changed(self, event):
        await self.send_json({"type": "chat.changed"})
