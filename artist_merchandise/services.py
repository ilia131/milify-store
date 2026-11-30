import hashlib
import json
from collections import defaultdict
from datetime import timedelta
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from live_events.services import audit
from subscriptions.models import Payment, PlatformRevenue, Wallet, WalletTransaction

from .checkout import allocation, breakdown, current_tax, history
from .models import CommissionPolicy, Order, OrderLine, Product, RevenueEntry, Shipment, Variant, VariantChange

PROVIDERS = ("DIRECT_BANK_GATEWAY", "SNAPP_PAY", "DIGIPAY", "TOROB_PAY", "TARA")


def snapshot_variant(variant):
    return {field: str(getattr(variant, field)) for field in (
        "original_price", "selling_price", "cost_price", "artist_estimated_profit", "stock", "active", "sku",
    )}


def record_variant(user, variant, before, *, reset_approval=True):
    after = snapshot_variant(variant)
    if before != after:
        VariantChange.objects.create(variant=variant, actor=user, before=before, after=after)
        audit(user, "merch_sku_change", variant)
    if reset_approval and (not before or any(before.get(key) != after[key] for key in after if key != "stock")):
        Product.objects.filter(pk=variant.product_id).update(state="DRAFT")


def held_reservations(now):
    return Q(shipment__order__expires_at__gt=now) | (
        Q(shipment__order__payment__purpose="MERCH_ZIBAL", shipment__order__payment__status="PENDING")
        & ~Q(shipment__order__payment__authority="")
    )


def available(variant, now):
    reserved = OrderLine.objects.filter(
        held_reservations(now), variant=variant, shipment__order__state="RESERVED",
    ).aggregate(quantity=Sum("quantity"))["quantity"] or 0
    return variant.stock - reserved


def commission_percent(at):
    percent = CommissionPolicy.objects.filter(effective_at__lte=at).order_by(
        "-effective_at", "-pk",
    ).values_list("platform_percent", flat=True).first()
    return percent if percent is not None else Decimal("40")


def price_items(variants, products, quantities, now):
    if not quantities or len(variants) != len(quantities):
        raise ValidationError("Unavailable SKU.")
    subtotals = {}
    stores = {}
    for variant in variants:
        product = products[variant.product_id]
        quantity = quantities[variant.pk]
        if (product.state != "APPROVED" or not product.active or not product.store.active or not variant.active
                or not product.category.active or quantity > variant.purchase_limit or quantity > available(variant, now)):
            raise ValidationError("SKU unavailable or purchase limit exceeded.")
        original, net = subtotals.get(product.store_id, (Decimal(0), Decimal(0)))
        subtotals[product.store_id] = (original + variant.original_price * quantity, net + variant.selling_price * quantity)
        stores[product.store_id] = product.store
    rate = current_tax(now)
    invoices = {pk: breakdown(*subtotals[pk], store.shipping_price, store.packaging_price, rate)
                for pk, store in stores.items()}
    invoice = {key: str(sum(Decimal(value[key]) for value in invoices.values()))
               for key in next(iter(invoices.values())) if key != "tax_rate"}
    invoice["tax_rate"] = str(rate)
    total = Decimal(invoice["total"])
    if total > Decimal("9999999999"):
        raise ValidationError("Order total exceeds supported amount.")
    return invoice, invoices, stores


def quote(items):
    quantities = {item["variant"]: item["quantity"] for item in items}
    if len(quantities) != len(items):
        raise ValidationError("Each SKU may occur once.")
    variants = list(Variant.objects.filter(pk__in=quantities).select_related("product__store", "product__category"))
    products = {variant.product_id: variant.product for variant in variants}
    invoice, shipments, _ = price_items(variants, products, quantities, timezone.now())
    return {"invoice": invoice, "shipments": shipments}


@transaction.atomic
def checkout(user, key, items, address=None, *, address_id=None, save_address=False):
    quantities = {item["variant"]: item["quantity"] for item in items}
    if len(quantities) != len(items):
        raise ValidationError("Each SKU may occur once.")
    payload = [sorted(quantities.items()), address] if address_id is None and not save_address else [
        sorted(quantities.items()), address, address_id, save_address,
    ]
    signature = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    variants = list(Variant.objects.select_for_update(of=("self",)).filter(pk__in=quantities)
                    .order_by("pk"))
    products = {p.pk: p for p in Product.objects.select_for_update(of=("self",))
                .filter(pk__in=[v.product_id for v in variants]).select_related("store", "category").order_by("pk")}
    get_user_model().objects.select_for_update().get(pk=user.pk)
    prior = Order.objects.filter(user=user, request_key=key).first()
    if prior:
        if prior.request_digest != signature:
            raise ValidationError("Request key already used.")
        return prior
    if len(variants) != len(quantities):
        raise ValidationError("Unavailable SKU.")
    if address_id is not None:
        from .models import CustomerAddress
        address = get_object_or_404(CustomerAddress, user=user, pk=address_id).details
    elif save_address:
        from .addresses import save_address as persist_address
        persist_address(user, {"details": address})
    now = timezone.now()
    invoice, invoices, stores = price_items(variants, products, quantities, now)
    total = Decimal(invoice["total"])
    order = Order.objects.create(user=user, request_key=key, request_digest=signature,
                                 address=address, total=total, invoice=invoice,
                                 platform_percent=commission_percent(now), expires_at=now + timedelta(minutes=15))
    shipments = {
        pk: Shipment.objects.create(order=order, store=store, price=store.shipping_price, method=store.shipping_method, invoice=invoices[pk],
            shipping_details={"weight_grams": sum(products[v.product_id].weight_grams * quantities[v.pk]
                              for v in variants if products[v.product_id].store_id == pk)})
        for pk, store in stores.items()
    }
    OrderLine.objects.bulk_create([
        OrderLine(shipment=shipments[products[v.product_id].store_id], variant=v, quantity=quantities[v.pk],
                  product_title=products[v.product_id].title, sku=v.sku, attributes=v.attributes,
                  original_price=v.original_price, selling_price=v.selling_price,
                  cost_price=v.cost_price, artist_estimated_profit=v.artist_estimated_profit)
        for v in variants
    ])
    history(order, user, "", "RESERVED")
    audit(user, "merch_reserve", order)
    return order


def locked_order(user, pk):
    filters = {"pk": pk}
    if user is not None:
        filters["user"] = user
    return get_object_or_404(Order.objects.select_for_update(), **filters)


def ensure_payable(order):
    if order.state != "RESERVED" or order.expires_at <= timezone.now():
        raise ValidationError("Reservation is not payable.")


def wallet_entry(wallet, order, amount, kind, return_request=None):
    wallet.balance += amount
    wallet.save(update_fields=["balance", "updated_at"])
    WalletTransaction.objects.create(wallet=wallet, merchandise_order=order, transaction_type=kind,
                                     amount=amount, payment=order.payment, merchandise_return=return_request)


def record_revenue(**fields):
    entry = RevenueEntry.objects.create(**fields)
    PlatformRevenue.objects.create(
        revenue_type="MERCH_" + entry.kind, amount=entry.platform_share,
        merchandise_entry=entry, description="Merchandise order revenue",
    )


def lock_order_stock(order):
    lines = list(OrderLine.objects.filter(shipment__order=order).select_related("shipment").order_by("pk"))
    variants = {variant.pk: variant for variant in Variant.objects.select_for_update()
                .filter(pk__in=[line.variant_id for line in lines]).order_by("pk")}
    return lines, variants


@transaction.atomic
def pay_wallet(user, pk):
    order = locked_order(user, pk)
    if order.state == "PAID":
        return order
    ensure_payable(order)
    if order.payment_id:
        raise ValidationError("Order has an external payment intent.")
    lines, variants = lock_order_stock(order)
    ensure_payable(order)
    wallet, _ = Wallet.objects.select_for_update().get_or_create(user=user)
    if wallet.balance < order.total:
        raise ValidationError("Insufficient Wallet balance.")
    ensure_payable(order)
    order.payment = Payment.objects.create(user=user, amount=order.total, purpose="MERCH_WALLET",
                                           status="SUCCESS", paid_at=timezone.now())
    wallet_entry(wallet, order, -order.total, "MERCH_PURCHASE")
    return finalize_paid_order(order, lines, variants, "merch_wallet_purchase")


def finalize_paid_order(order, lines, variants, audit_action):
    from .notifications import notify

    percent = order.platform_percent
    if percent is None:
        percent = commission_percent(timezone.now())
    processed = defaultdict(Decimal)
    for line in lines:
        variant = variants[line.variant_id]
        if variant.stock < line.quantity:
            raise ValidationError("SKU is no longer available.")
        before = snapshot_variant(variant)
        variant.stock -= line.quantity
        variant.save(update_fields=["stock"])
        record_variant(order.user, variant, before, reset_approval=False)
        if variant.stock == 0:
            notify(line.shipment.store.artist, "تنوع محصول ناموجود شد", line.product_title)
        gross = line.selling_price * line.quantity
        cost = line.cost_price * line.quantity
        profit = gross - cost
        platform = (max(profit, Decimal(0)) * percent / 100).quantize(Decimal(1), rounding=ROUND_DOWN)
        net = Decimal(line.shipment.invoice.get("product_subtotal", "0"))
        tax_total = Decimal(line.shipment.invoice.get("tax", "0"))
        tax = allocation(tax_total, net, processed[line.shipment_id], gross, ROUND_HALF_UP) if net else Decimal(0)
        processed[line.shipment_id] += gross
        record_revenue(line=line, kind="SALE", gross=gross, cost=cost, profit=profit, quantity=line.quantity, tax=tax,
                                    platform_percent=percent, platform_share=platform, artist_share=profit-platform)
    order.state = "PAID"
    order.save(update_fields=["payment", "state"])
    order.shipments.update(state="PAID")
    for shipment in order.shipments.select_related("store__artist"):
        notify(shipment.store.artist, "سفارش جدید پرداخت شد", "جزئیات سفارش در پنل فروشگاه قابل مشاهده است.")
    history(order, order.user, "RESERVED", "PAID")
    audit(order.user, audit_action, order)
    return order


@transaction.atomic
def prepare_external(user, pk, provider):
    order = locked_order(user, pk)
    ensure_payable(order)
    purpose = "MERCH_" + provider
    if order.payment_id:
        if order.payment.purpose != purpose:
            raise ValidationError("Order already has a different payment intent.")
    else:
        order.payment = Payment.objects.create(user=user, amount=order.total, purpose=purpose)
        order.save(update_fields=["payment"])
        audit(user, "merch_payment_pending", order)
    return order.payment


@transaction.atomic
def cancel(user, pk):
    from .notifications import notify

    order = locked_order(user, pk)
    if order.state == "CANCELLED":
        return order
    if order.state != "RESERVED":
        raise ValidationError("Only an unpaid order may be cancelled.")
    if order.payment_id and order.payment.purpose == "MERCH_ZIBAL" and order.payment.status == "PENDING":
        raise ValidationError("ابتدا وضعیت پرداخت زیبال را بررسی کنید.")
    order.state = "CANCELLED"
    order.save(update_fields=["state"])
    order.shipments.update(state="CANCELLED")
    history(order, user, "RESERVED", "CANCELLED")
    if order.payment_id:
        Payment.objects.filter(pk=order.payment_id, status="PENDING").update(status="CANCELLED")
    audit(user, "merch_cancel", order)
    for shipment in order.shipments.select_related("store__artist"):
        notify(shipment.store.artist, "سفارش لغو شد", "جزئیات سفارش در پنل فروشگاه قابل مشاهده است.")
    return order


@transaction.atomic
def shipment_transition(actor, pk, state, tracking="", metadata=None, *, store_admin=False):
    from store_admin.access import capabilities

    delegated = store_admin and "shipping" in capabilities(actor)
    shipment = get_object_or_404(Shipment, pk=pk)
    order = locked_order(None, shipment.order_id)
    shipment = Shipment.objects.select_for_update().select_related("store__artist").get(pk=pk)
    if order.state != "PAID":
        raise ValidationError("Order is not paid.")
    if state == "RETURN_REQUESTED":
        if order.user_id != actor.pk:
            raise PermissionDenied()
    elif not (actor.is_superuser or delegated) and shipment.store.artist.user_id != actor.pk:
        raise PermissionDenied()
    transitions = {
        "PAID": {"PROCESSING"}, "PROCESSING": {"PACKED", "PACKING"},
        "PACKED": {"SHIPPED", "READY_TO_SHIP"}, "PACKING": {"READY_TO_SHIP"},
        "READY_TO_SHIP": {"SHIPPED"}, "SHIPPED": {"IN_TRANSIT", "DELIVERED", "DELIVERY_FAILED"},
        "IN_TRANSIT": {"OUT_FOR_DELIVERY", "DELIVERED", "DELIVERY_FAILED"},
        "OUT_FOR_DELIVERY": {"DELIVERED", "DELIVERY_FAILED"}, "DELIVERY_FAILED": {"OUT_FOR_DELIVERY"},
        "DELIVERED": {"RETURN_REQUESTED"}, "RETURN_REQUESTED": {"RETURNED"},
    }
    previous = shipment.state
    if state not in transitions.get(previous, set()):
        raise ValidationError("Invalid shipment transition.")
    if state == "SHIPPED":
        if not tracking:
            raise ValidationError("Tracking code required.")
        shipment.tracking = tracking
        shipment.shipped_at = timezone.now()
    if state == "DELIVERED":
        shipment.delivered_at = timezone.now()
    if state == "RETURN_REQUESTED" and shipment.delivered_at < timezone.now() - timedelta(days=7):
        raise ValidationError("Return request period expired.")
    if metadata and state != "RETURN_REQUESTED":
        shipment.shipping_details = {**shipment.shipping_details, **metadata}
    if state == "PROCESSING":
        shipment.shipping_details["prepared_at"] = timezone.now().isoformat()
    shipment.state = state
    shipment.save(update_fields=["state", "tracking", "shipped_at", "delivered_at", "shipping_details"])
    history(order, actor, previous, state, shipment=shipment, note=(metadata or {}).get("notes", ""), admin_actor=delegated)
    audit(actor, "merch_" + state.lower(), shipment)
    return shipment


@transaction.atomic
def refund(actor, pk):
    if not actor.is_superuser:
        raise PermissionDenied()
    order = locked_order(None, pk)
    if order.state == "REFUNDED":
        return order
    if (order.state != "PAID" or order.payment.purpose != "MERCH_WALLET"
            or order.shipments.exclude(state="RETURNED").exists()
            or order.shipments.filter(return_requests__state__in=["RECEIVED", "REFUNDED"]).exists()):
        raise ValidationError("All shipments must be returned before a full Wallet refund.")
    wallet = Wallet.objects.select_for_update().get(user=order.user)
    wallet_entry(wallet, order, order.total, "REFUND")
    for sale in RevenueEntry.objects.filter(line__shipment__order=order, kind="SALE"):
        record_revenue(line_id=sale.line_id, kind="REFUND", gross=-sale.gross, cost=-sale.cost, quantity=sale.quantity, tax=-sale.tax,
                                    provider_fees=-sale.provider_fees, profit=-sale.profit,
                                    platform_percent=sale.platform_percent, platform_share=-sale.platform_share,
                                    artist_share=-sale.artist_share)
    order.state = "REFUNDED"
    order.save(update_fields=["state"])
    order.shipments.update(state="REFUNDED")
    history(order, actor, "PAID", "REFUNDED")
    audit(actor, "merch_wallet_refund", order)
    return order
