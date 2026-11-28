from datetime import timedelta
from decimal import Decimal, ROUND_DOWN

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from subscriptions.models import Payment, Wallet, WalletTransaction

from .models import CommissionPolicy, FinanceAudit, LiveEvent, Ticket, TicketOrder


def audit(actor, action, obj):
    FinanceAudit.objects.create(actor=actor, action=action, reference=str(obj.pk))


def held(event, now):
    return event.orders.filter(
        Q(state="PAID") | Q(state="RESERVED", expires_at__gt=now)
    ).aggregate(total=Sum("quantity"))["total"] or 0


@transaction.atomic
def reserve(user, event_id, key, quantity):
    event = get_object_or_404(LiveEvent.objects.select_for_update(), pk=event_id)
    get_user_model().objects.select_for_update().get(pk=user.pk)
    existing = TicketOrder.objects.filter(user=user, request_key=key).first()
    if existing:
        if existing.event_id != event_id or existing.quantity != quantity:
            raise ValidationError("Reservation key already used with different parameters.")
        return existing
    now = timezone.now()
    if event.state != "SALES_OPEN" or not event.sales_start <= now < event.sales_end:
        raise ValidationError("Ticket sales are closed.")
    if held(event, now) + quantity > event.capacity:
        raise ValidationError("Insufficient ticket capacity.")
    order = TicketOrder.objects.create(event=event, user=user, request_key=key, quantity=quantity,
                                       total=event.price * quantity,
                                       expires_at=min(event.sales_end, now + timedelta(minutes=15)))
    audit(user, "reserve", order)
    return order


def locked_order(pk, user=None):
    query = TicketOrder.objects.select_for_update()
    if user is not None:
        query = query.filter(user=user)
    # Lock the event before the order in all capacity-changing workflows.
    scoped = TicketOrder.objects.filter(user=user) if user is not None else TicketOrder.objects.all()
    event_id = get_object_or_404(scoped.only("event_id"), pk=pk).event_id
    event = LiveEvent.objects.select_for_update().get(pk=event_id)
    order = get_object_or_404(query, pk=pk)
    order.event = event
    return order


def ensure_payable(order):
    if order.state != "RESERVED" or order.expires_at <= timezone.now() or order.event.state == "CANCELLED":
        raise ValidationError("Reservation is no longer payable.")


@transaction.atomic
def pay_wallet(user, pk):
    order = locked_order(pk, user)
    if order.state == "PAID":
        return order
    ensure_payable(order)
    if order.payment_id:
        raise ValidationError("This reservation already has a bank payment intent.")
    wallet, _ = Wallet.objects.select_for_update().get_or_create(user=user)
    if wallet.balance < order.total:
        raise ValidationError({"code": "insufficient_balance", "detail": "A bank payment intent may be requested."})
    payment = Payment.objects.create(user=user, amount=order.total, status="SUCCESS", paid_at=timezone.now(),
                                     purpose="TICKET_WALLET")
    post_ledger(wallet, -order.total, "TICKET_PURCHASE", payment, order)
    percent = CommissionPolicy.objects.filter(effective_at__lte=timezone.now()).order_by("-effective_at", "-pk").values_list("platform_percent", flat=True).first()
    order.platform_percent = percent if percent is not None else Decimal("50")
    order.platform_amount = (order.total * order.platform_percent / 100).quantize(Decimal("1"), rounding=ROUND_DOWN)
    order.artist_amount = order.total - order.platform_amount
    order.payment = payment
    order.state = "PAID"
    order.save(update_fields=["platform_percent", "platform_amount", "artist_amount", "payment", "state"])
    Ticket.objects.bulk_create([Ticket(order=order) for _ in range(order.quantity)])
    audit(user, "wallet_purchase", order)
    return order


def post_ledger(wallet, amount, kind, payment, order):
    wallet.balance += amount
    wallet.save(update_fields=["balance", "updated_at"])
    WalletTransaction.objects.create(wallet=wallet, amount=amount, transaction_type=kind, payment=payment, ticket_order=order)


@transaction.atomic
def cancel_order(user, pk):
    order = locked_order(pk, user)
    if order.state == "CANCELLED":
        return order
    if order.state != "RESERVED":
        raise ValidationError("Only unpaid reservations may be cancelled here.")
    order.state = "CANCELLED"
    order.save(update_fields=["state"])
    if order.payment_id:
        Payment.objects.filter(pk=order.payment_id, status="PENDING").update(status="CANCELLED")
    audit(user, "cancel_reservation", order)
    return order


@transaction.atomic
def refund(actor, pk):
    if not actor.is_superuser:
        raise PermissionDenied()
    order = locked_order(pk)
    if order.state == "REFUNDED":
        return order
    if order.state != "PAID" or order.payment.purpose != "TICKET_WALLET" or order.tickets.filter(used_at__isnull=False).exists():
        raise ValidationError("Order is not eligible for a wallet refund.")
    deadline = order.event.refundable_until
    if order.event.state != "CANCELLED" and (not deadline or timezone.now() >= min(deadline, order.event.starts_at)):
        raise ValidationError("Refund period has elapsed or refunds are disabled.")
    wallet = Wallet.objects.select_for_update().get(user=order.user)
    post_ledger(wallet, order.total, "REFUND", order.payment, order)
    order.state = "REFUNDED"
    order.save(update_fields=["state"])
    audit(actor, "wallet_refund", order)
    return order


@transaction.atomic
def redeem(actor, token):
    ticket = get_object_or_404(Ticket.objects.select_related("order"), pk=token)
    order = locked_order(ticket.order_id)
    if not actor.is_superuser and order.event.artist.user_id != actor.pk:
        raise PermissionDenied()
    ticket = Ticket.objects.select_for_update().get(pk=token)
    now = timezone.now()
    if order.state != "PAID" or order.event.state == "CANCELLED" or ticket.used_at or not order.event.starts_at <= now < order.event.ends_at:
        raise ValidationError("Ticket is not valid for entry.")
    ticket.used_at = now
    ticket.save(update_fields=["used_at"])
    audit(actor, "redeem_ticket", ticket)
    return ticket


@transaction.atomic
def change_event_state(actor, event_id, state):
    if not actor.is_superuser:
        raise PermissionDenied()
    event = get_object_or_404(LiveEvent.objects.select_for_update(), pk=event_id)
    transitions = {
        "DRAFT": {"PUBLISHED", "REJECTED"},
        "REJECTED": {"DRAFT"},
        "PUBLISHED": {"SALES_OPEN", "CANCELLED"},
        "SALES_OPEN": {"SALES_CLOSED", "CANCELLED"},
        "SALES_CLOSED": {"COMPLETED", "CANCELLED"},
    }
    if not isinstance(state, str) or state not in transitions.get(event.state, set()):
        raise ValidationError("Invalid state transition.")
    if state == "COMPLETED" and event.ends_at > timezone.now():
        raise ValidationError("Event has not ended.")
    event.state = state
    event.save(update_fields=["state"])
    audit(actor, "event_" + state.lower(), event)
    return event
