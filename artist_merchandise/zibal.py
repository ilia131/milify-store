import logging
import re
from urllib.parse import urlsplit

import requests
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from live_events.services import audit
from subscriptions.models import Payment

from . import services
from .checkout import history
from .models import Order

logger = logging.getLogger(__name__)
METHOD = "DIRECT_BANK_GATEWAY"
PURPOSE = "MERCH_ZIBAL"
TRACK = re.compile(r"[1-9][0-9]{0,19}")


class GatewayUnavailable(APIException):
    status_code = 503
    default_detail = "درگاه زیبال در دسترس نیست. دوباره تلاش کنید."


def enabled():
    merchant = settings.ZIBAL_MERCHANT
    try:
        callback = urlsplit(settings.ZIBAL_CALLBACK_URL)
    except ValueError:
        return False
    return (
        bool(merchant) and merchant.lower() not in {"your_zibal_merchant_code", "zibal"}
        and settings.ZIBAL_BASE_URL.rstrip("/") == "https://gateway.zibal.ir"
        and callback.scheme == "https" and bool(callback.hostname) and not callback.username
        and not callback.query and not callback.fragment
        and callback.path == "/api/payments/zibal/callback/"
    )


def positive_number(value):
    value = str(value)
    return value if TRACK.fullmatch(value) else None


def request_gateway(operation, **payload):
    if not enabled():
        raise GatewayUnavailable()
    try:
        response = requests.post(
            f"{settings.ZIBAL_BASE_URL.rstrip('/')}/v1/{operation}",
            json={"merchant": settings.ZIBAL_MERCHANT, **payload},
            timeout=(2, 5), allow_redirects=False,
        )
        if response.status_code != 200:
            raise ValueError("Unexpected HTTP status")
        result = response.json()
        if not isinstance(result, dict) or type(result.get("result")) is not int:
            raise ValueError("Invalid response format")
        return result
    except (requests.RequestException, ValueError):
        logger.warning("Zibal %s unavailable or returned an invalid response", operation)
        raise GatewayUnavailable() from None


def rial(amount):
    return int(amount * 10)


@transaction.atomic
def start(user, pk):
    if not enabled():
        raise GatewayUnavailable()
    order = services.locked_order(user, pk)
    if order.payment_id:
        payment = order.payment
        if payment.purpose == PURPOSE and order.state == "RESERVED" and payment.status == "PENDING":
            if order.expires_at > timezone.now():
                return payment
            raise ValidationError("رزرو منقضی شده است. وضعیت پرداخت را بررسی کنید.")
        raise ValidationError("این سفارش قبلاً وارد فرایند پرداخت شده است.")
    _, variants = services.lock_order_stock(order)
    get_user_model().objects.select_for_update().get(pk=user.pk)
    services.ensure_payable(order)
    if Order.objects.filter(user=user, state="RESERVED", payment__purpose=PURPOSE, payment__status="PENDING").exists():
        raise ValidationError("ابتدا نتیجهٔ پرداخت آنلاین قبلی را در سفارش‌های من بررسی کنید.")
    if not variants:
        raise ValidationError("سفارش موردی برای پرداخت ندارد.")
    payment = Payment.objects.create(user=user, amount=order.total, purpose=PURPOSE)
    result = request_gateway(
        "request", amount=rial(order.total), orderId=str(order.pk), callbackUrl=settings.ZIBAL_CALLBACK_URL,
    )
    authority = positive_number(result.get("trackId"))
    if result["result"] != 100 or not authority:
        logger.warning("Zibal rejected a merchandise payment request with code %s", result["result"])
        raise GatewayUnavailable()
    payment.authority = authority
    payment.save(update_fields=["authority"])
    order.payment = payment
    order.save(update_fields=["payment"])
    audit(user, "merch_zibal_requested", order)
    return payment


def checkout_url(payment):
    return f"{settings.ZIBAL_BASE_URL.rstrip('/')}/start/{payment.authority}"


def check_callback(authority):
    if not positive_number(authority):
        return None
    order_id = Order.objects.filter(payment__authority=authority, payment__purpose=PURPOSE).values_list("pk", flat=True).first()
    if order_id is not None:
        verify(order_id)
    return order_id


@transaction.atomic
def verify(order_id, user=None):
    order = services.locked_order(user, order_id)
    if not order.payment_id or order.payment.purpose != PURPOSE:
        raise ValidationError("پرداخت زیبال برای این سفارش ثبت نشده است.")
    payment = order.payment
    if order.state != "RESERVED" or payment.status != "PENDING":
        return order

    # Hold the order lock to serialize callbacks. Inventory stays reserved until
    # a definitive gateway outcome, including when our 15-minute checkout expires.
    result = request_gateway("verify", trackId=int(payment.authority))
    # A retry after a gateway success can return only "already verified".
    # Recover settlement details through the provider, never from the callback.
    if result["result"] == 201:
        result = request_gateway("inquiry", trackId=int(payment.authority))
    status = result.get("status")
    code = result["result"]
    if code == 202 and type(status) is int and status in range(3, 13):
        state = "CANCELLED" if status == 3 else "FAILED"
        payment.status = order.state = state
        payment.save(update_fields=["status"])
        order.save(update_fields=["state"])
        order.shipments.update(state="CANCELLED")
        history(order, order.user, "RESERVED", state)
        audit(order.user, f"merch_zibal_{state.lower()}", order)
        return order

    if code == 202 and status in (-2, -1):
        return order

    reference = positive_number(result.get("refNumber"))
    if (code != 100 or type(status) is not int or status != 1
            or positive_number(result.get("amount")) != str(rial(order.total))
            or payment.amount != order.total or result.get("orderId") != str(order.pk)
            or ("trackId" in result and positive_number(result["trackId"]) != payment.authority)
            or not reference):
        logger.warning("Zibal verification needs reconciliation for merchandise order %s", order.pk)
        raise GatewayUnavailable()

    lines, variants = services.lock_order_stock(order)
    try:
        with transaction.atomic():
            payment.status = "SUCCESS"
            payment.paid_at = timezone.now()
            payment.ref_id = reference
            payment.save(update_fields=["status", "paid_at", "ref_id"])
    except IntegrityError:
        logger.error("Duplicate Zibal reference for merchandise order %s", order.pk)
        raise GatewayUnavailable() from None
    return services.finalize_paid_order(order, lines, variants, "merch_zibal_paid")
