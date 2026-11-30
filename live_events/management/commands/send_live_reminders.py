from datetime import timedelta
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from accounts.models import UserNotification
from live_events.models import EventReminder


class Command(BaseCommand):
    help = "Deliver due in-app live event reminders; schedule every minute."

    def handle(self, **options):
        now = timezone.now()
        with transaction.atomic():
            reminders = EventReminder.objects.select_for_update().select_related("event").filter(
                sent_at__isnull=True, event__state__in=["PUBLISHED", "SALES_OPEN", "SALES_CLOSED"],
                event__starts_at__range=(now, now + timedelta(minutes=15)))
            for reminder in reminders:
                UserNotification.objects.create(user_id=reminder.user_id, title=reminder.event.title,
                    message="رویداد به‌زودی آغاز می‌شود", url="/events", notification_type="live_event")
                reminder.sent_at = now
                reminder.save(update_fields=["sent_at"])
