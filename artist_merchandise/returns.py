from collections import Counter
from datetime import timedelta
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from live_events.services import audit
from subscriptions.models import Wallet

from .checkout import allocation, history
from .models import ReturnRequest, RevenueEntry, Shipment, Variant
from .notifications import notify
from .services import locked_order, record_revenue, wallet_entry

CLOSED = ("REJECTED", "CANCELLED")


@transaction.atomic
def request_return(actor, shipment_id, lines, **fields):
    shipment = get_object_or_404(Shipment.objects.filter(order__user=actor), pk=shipment_id)
    order = locked_order(actor, shipment.order_id)
    shipment.refresh_from_db()
    if (order.state != "PAID" or shipment.state != "DELIVERED" or not shipment.delivered_at
            or shipment.delivered_at < timezone.now() - timedelta(days=7)):
        raise ValidationError("Return is unavailable.")
    used = Counter()
    for existing in shipment.return_requests.exclude(state__in=CLOSED).only("lines"):
        used.update({item["line"]: item["quantity"] for item in existing.lines})
    order_lines = {line.pk: line for line in shipment.lines.all()}
    identifiers = set()
    for item in lines:
        line = order_lines.get(item["line"])
        if not line or line.pk in identifiers or item["quantity"] + used[line.pk] > line.quantity:
            raise ValidationError("Invalid return quantity or order line.")
        identifiers.add(line.pk)
    request = ReturnRequest.objects.create(shipment=shipment, lines=lines, **fields)
    history(order, actor, "", "REQUESTED", shipment=shipment, note=f"Return {request.pk}")
    audit(actor, "merch_return_requested", request)
    notify(shipment.store.artist, "درخواست مرجوعی ثبت شد", "وضعیت مرجوعی در جزئیات سفارش قابل مشاهده است.")
    return request


@transaction.atomic
def transition(actor, pk, state, restock=False, *, store_admin=False):
    from store_admin.access import capabilities

    delegated = store_admin and "returns" in capabilities(actor)
    entry = get_object_or_404(ReturnRequest.objects.select_related("shipment__store__artist"), pk=pk)
    order = locked_order(None, entry.shipment.order_id)
    entry.refresh_from_db()
    buyer = actor.pk == order.user_id
    seller = actor.pk == entry.shipment.store.artist.user_id
    allowed = (actor.is_superuser if state == "REFUNDED" else
               buyer if state in {"RETURN_IN_TRANSIT", "CANCELLED"} else actor.is_superuser or delegated or seller)
    if not allowed:
        raise PermissionDenied()
    previous = entry.state
    if state == "REFUNDED" and previous == "REFUNDED":
        return entry
    transitions = {
        "REQUESTED": {"UNDER_REVIEW", "CANCELLED"},
        "UNDER_REVIEW": {"APPROVED", "REJECTED", "CANCELLED"},
        "APPROVED": {"RETURN_IN_TRANSIT", "CANCELLED"},
        "RETURN_IN_TRANSIT": {"RECEIVED"},
        "RECEIVED": {"REFUNDED"},
    }
    if order.state != "PAID" or state not in transitions.get(previous, set()):
        raise ValidationError("Invalid return transition.")
    if state == "RECEIVED":
        entry.restock = restock
    if state == "REFUNDED":
        credit_return(order, entry)
    entry.state = state
    entry.save(update_fields=["state", "restock", "refund_amount"])
    history(order, actor, previous, state, shipment=entry.shipment, note=f"Return {entry.pk}", admin_actor=delegated)
    audit(actor, "merch_return_" + state.lower(), entry)
    return entry


def credit_return(order, entry):
    if order.payment.purpose != "MERCH_WALLET":
        raise ValidationError("Only Wallet orders can be refunded.")
    counts = Counter()
    for prior in entry.shipment.return_requests.filter(state="REFUNDED").only("lines"):
        counts.update({item["line"]: item["quantity"] for item in prior.lines})
    selected = {item["line"]: item["quantity"] for item in entry.lines}
    rows = list(entry.shipment.lines.order_by("pk"))
    variants = {}
    if entry.restock:
        variants = {variant.pk: variant for variant in Variant.objects.select_for_update().filter(
            pk__in=[line.variant_id for line in rows if line.pk in selected]).order_by("pk")}
    wallet = Wallet.objects.select_for_update().get(user=order.user)
    tax_total = Decimal(entry.shipment.invoice.get("tax", "0"))
    net_total = Decimal(entry.shipment.invoice.get("product_subtotal", "0"))
    processed_net = Decimal(0)
    total = Decimal(0)
    for line in rows:
        quantity = selected.get(line.pk, 0)
        if quantity:
            sale = RevenueEntry.objects.get(line=line, kind="SALE")
            tax = allocation(tax_total, net_total, processed_net + line.selling_price * counts[line.pk],
                             line.selling_price * quantity, ROUND_HALF_UP) if net_total else Decimal(0)
            platform = allocation(sale.platform_share, line.quantity, counts[line.pk], quantity, ROUND_DOWN)
            gross = line.selling_price * quantity
            cost = line.cost_price * quantity
            profit = gross - cost
            record_revenue(line=line, kind="REFUND", return_request=entry, gross=-gross, cost=-cost, quantity=quantity, tax=-tax,
                           profit=-profit, platform_percent=sale.platform_percent, platform_share=-platform,
                           artist_share=-(profit-platform))
            total += gross + tax
            if entry.restock:
                variant = variants[line.variant_id]
                variant.stock += quantity
                variant.save(update_fields=["stock"])
        processed_net += line.selling_price * line.quantity
    wallet_entry(wallet, order, total, "MERCH_RETURN", return_request=entry)
    entry.refund_amount = total
