import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "backend.settings")
django_application = get_asgi_application()

from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import OriginValidator
from django.conf import settings
from django.urls import path

from listening_rooms.consumers import RoomConsumer
from live_events.consumers import BroadcastChatConsumer

application = ProtocolTypeRouter({
    "http": django_application,
    "websocket": OriginValidator(URLRouter([
        path("ws/broadcasts/<uuid:stream_id>/", BroadcastChatConsumer.as_asgi()),
        path("ws/listening-rooms/<uuid:room_id>/", RoomConsumer.as_asgi()),
    ]), [*settings.ALLOWED_HOSTS, settings.FRONTEND_URL]),
})
