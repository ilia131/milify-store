from django.apps import AppConfig


class ListeningRoomsConfig(AppConfig):
    name = "listening_rooms"

    def ready(self):
        from . import schema  # noqa: F401
