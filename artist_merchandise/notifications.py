from accounts.models import UserNotification


def notify(artist, title, message):
    if artist.user_id:
        UserNotification.objects.create(
            user_id=artist.user_id, title=title, message=message, notification_type="artist_store",
        )
