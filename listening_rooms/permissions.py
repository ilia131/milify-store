from rest_framework.permissions import BasePermission


class RoomHostPermission(BasePermission):
    message = "Only the host can do this."

    def has_object_permission(self, request, view, room):
        return room.host_id == request.user.pk
