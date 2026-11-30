from decimal import Decimal, ROUND_HALF_UP

from django.utils import timezone

from .models import OrderStatusHistory, TaxPolicy


def current_tax(now=None):
    rate = TaxPolicy.objects.filter(effective_at__lte=now or timezone.now()).order_by(
        "-effective_at", "-pk",
    ).values_list("rate", flat=True).first()
    return Decimal("10") if rate is None else rate


def breakdown(original, net, shipping, packaging, rate):
    tax = (net * rate / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return {
        "original_subtotal": str(original), "product_discount": str(original - net),
        "product_subtotal": str(net), "tax_rate": str(rate), "tax": str(tax),
        "shipping": str(shipping), "shipping_discount": "0", "packaging": str(packaging),
        "service_fee": "0", "total": str(net + tax + shipping + packaging),
    }


def history(order, actor, previous, current, *, shipment=None, note="", admin_actor=False):
    role = "SYSTEM"
    if actor is not None:
        role = "ADMIN" if actor.is_superuser or admin_actor else "CUSTOMER" if actor.pk == order.user_id else "ARTIST"
    OrderStatusHistory.objects.create(order=order, shipment=shipment, actor=actor, actor_role=role,
        previous=previous, current=current, note=note, tracking=shipment.tracking if shipment else "")



def allocation(total, count, start, quantity, rounding):
    def rounded(through):
        return (total * through / count).quantize(Decimal("1"), rounding=rounding)
    return rounded(start + quantity) - rounded(start)
