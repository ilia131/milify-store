import uuid

from django.conf import settings
from django.db import models


class LiveEvent(models.Model):
    class State(models.TextChoices):
        DRAFT = "DRAFT"
        REJECTED = "REJECTED"
        PUBLISHED = "PUBLISHED"
        SALES_OPEN = "SALES_OPEN"
        SALES_CLOSED = "SALES_CLOSED"
        COMPLETED = "COMPLETED"
        CANCELLED = "CANCELLED"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    artist = models.ForeignKey("artists.Artist", on_delete=models.PROTECT)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    cover = models.ImageField(upload_to="events/covers/", blank=True)
    poster = models.ImageField(upload_to="events/posters/", blank=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    timezone = models.CharField(max_length=64)
    venue = models.CharField(max_length=200, blank=True)
    address = models.CharField(max_length=500, blank=True)
    venue_url = models.URLField(blank=True)
    online = models.BooleanField(default=False)
    entry_url = models.URLField(blank=True)
    capacity = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=0)
    sales_start = models.DateTimeField()
    sales_end = models.DateTimeField()
    refund_policy = models.TextField(blank=True)
    refundable_until = models.DateTimeField(null=True, blank=True)
    state = models.CharField(max_length=16, choices=State.choices, default=State.DRAFT)


class TicketOrder(models.Model):
    class State(models.TextChoices):
        RESERVED = "RESERVED"
        PAID = "PAID"
        CANCELLED = "CANCELLED"
        REFUNDED = "REFUNDED"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(LiveEvent, related_name="orders", on_delete=models.PROTECT)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    request_key = models.UUIDField()
    quantity = models.PositiveSmallIntegerField()
    total = models.DecimalField(max_digits=12, decimal_places=0)
    expires_at = models.DateTimeField()
    state = models.CharField(max_length=12, choices=State.choices, default=State.RESERVED)
    payment = models.OneToOneField("subscriptions.Payment", null=True, on_delete=models.PROTECT)
    platform_percent = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    platform_amount = models.DecimalField(max_digits=12, decimal_places=0, null=True)
    artist_amount = models.DecimalField(max_digits=12, decimal_places=0, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "request_key"], name="unique_ticket_reservation_key")]
        indexes = [models.Index(fields=["event", "state", "expires_at"])]


class Ticket(models.Model):
    token = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(TicketOrder, related_name="tickets", on_delete=models.PROTECT)
    used_at = models.DateTimeField(null=True)


class CommissionPolicy(models.Model):
    platform_percent = models.DecimalField(max_digits=5, decimal_places=2)
    effective_at = models.DateTimeField(db_index=True)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    note = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(platform_percent__gte=0, platform_percent__lte=100), name="ticket_commission_range")]


class FinanceAudit(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=48)
    reference = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
