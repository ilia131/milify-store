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


def enabled(callback_url=None):
    merchant = settings.ZIBAL_MERCHANT
    try:
        callback = urlsplit(callback_url if callback_url is not None else settings.ZIBAL_CALLBACK_URL)
    except ValueError:
        return False
    return (
        bool(merchant) and merchant.lower() not in {"your_zibal_merchant_code", "zibal"}
        and settings.ZIBAL_BASE_URL.rstrip("/") == "https://gateway.zibal.ir"
        and callback.scheme == "https" and bool(callback.hostname) and not callback.username
        and not callback.query and not callback.fragment
        and callback.path == ("/api/subscriptions/zibal/callback/" if callback_url is not None
                              else "/api/payments/zibal/callback/")
    )


def positive_number(value):
    value = str(value)
    return value if TRACK.fullmatch(value) else None


def request_gateway(operation, *, callback_url=None, **payload):
    if not enabled(callback_url):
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



def start(user, pk):
    if not enabled():
        raise GatewayUnavailable()

    now = timezone.now()

    # Preserve idempotency for an active payment on this same order.
    current = (
        Order.objects.filter(pk=pk, user=user)
        .select_related("payment")
        .first()
    )

    if current and current.payment_id:
        payment = current.payment
        if (
            payment.purpose == PURPOSE
            and payment.status == "PENDING"
            and current.state == "RESERVED"
            and current.expires_at > now
        ):
            return payment

    # Reconcile older unresolved payments outside the transaction.
    pending_ids = list(
        Order.objects.filter(
            user=user,
            state="RESERVED",
            payment__purpose=PURPOSE,
            payment__status="PENDING",
        )
        .exclude(pk=pk)
        .order_by("created_at")
        .values_list("pk", flat=True)
    )

    # An expired payment on the current order must also be checked.
    if (
        current
        and current.payment_id
        and current.payment.purpose == PURPOSE
        and current.payment.status == "PENDING"
        and current.state == "RESERVED"
    ):
        pending_ids.insert(0, current.pk)

    for previous_id in pending_ids:
        previous = verify(previous_id, user=user)

        if previous.state == "PAID":
            raise ValidationError(
                "پرداخت سفارش قبلی با موفقیت انجام شده است. "
                "ابتدا سفارش‌های من را بررسی کنید."
            )

    return _start_locked(user, pk)


@transaction.atomic
def _start_locked(user, pk):
    order = services.locked_order(user, pk)

    previous_payment = order.payment if order.payment_id else None

    if previous_payment:
        if previous_payment.purpose != PURPOSE:
            raise ValidationError("این سفارش قبلاً با روش دیگری پرداخت شده است.")

        if previous_payment.status == "PENDING":
            if order.state == "RESERVED" and order.expires_at > timezone.now():
                return previous_payment
            raise ValidationError(
                "وضعیت پرداخت قبلی هنوز مشخص نشده است. "
                "ابتدا وضعیت پرداخت را بررسی کنید."
            )

        if previous_payment.status == "SUCCESS" or order.state == "PAID":
            raise ValidationError("این سفارش قبلاً پرداخت شده است.")

        if order.state not in ("RESERVED", "FAILED"):
            raise ValidationError("امکان پرداخت مجدد این سفارش وجود ندارد.")

    lines, variants = services.lock_order_stock(order)

    if not variants:
        raise ValidationError("سفارش موردی برای پرداخت ندارد.")

    now = timezone.now()

    # Restore an old failed reservation only after checking current stock.
    if order.state == "FAILED":
        quantities = {}
        for line in lines:
            quantities[line.variant_id] = quantities.get(line.variant_id, 0) + line.quantity

        for variant_id, quantity in quantities.items():
            variant = variants[variant_id]
            if services.available(variant, now) < quantity:
                raise ValidationError(
                    "موجودی این سفارش دیگر کافی نیست. لطفاً سفارش جدیدی ثبت کنید."
                )

        order.state = "RESERVED"
        order.shipments.update(state="PENDING")
        history(order, user, "FAILED", "RESERVED")
        order.expires_at = now + timedelta(minutes=15)
        order.save(update_fields=["state", "expires_at"])

    elif order.expires_at <= now:
        quantities = {}
        for line in lines:
            quantities[line.variant_id] = quantities.get(line.variant_id, 0) + line.quantity

        for variant_id, quantity in quantities.items():
            if services.available(variants[variant_id], now) < quantity:
                raise ValidationError(
                    "مهلت رزرو تمام شده و موجودی کافی نیست. لطفاً سفارش جدیدی ثبت کنید."
                )

        order.expires_at = now + timedelta(minutes=15)
        order.save(update_fields=["expires_at"])

    # Serialize payment initiation for this user.
    get_user_model().objects.select_for_update().get(pk=user.pk)

    services.ensure_payable(order)

    if Order.objects.filter(
        user=user,
        state="RESERVED",
        payment__purpose=PURPOSE,
        payment__status="PENDING",
    ).exclude(pk=order.pk).exists():
        raise ValidationError(
            "وضعیت پرداخت قبلی هنوز مشخص نشده است. "
            "ابتدا سفارش‌های من را بررسی کنید."
        )

    if not variants:
        raise ValidationError("سفارش موردی برای پرداخت ندارد.")

    payment = Payment.objects.create(
        user=user,
        amount=order.total,
        purpose=PURPOSE,
    )

    result = request_gateway(
        "request",
        amount=rial(order.total),
        orderId=str(order.pk),
        callbackUrl=settings.ZIBAL_CALLBACK_URL,
    )

    authority = positive_number(result.get("trackId"))
    if result["result"] != 100 or not authority:
        logger.warning(
            "Zibal rejected a merchandise payment request with code %s",
            result["result"],
        )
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
    if code == 202 and (
        status is None or
        (type(status) is int and status in range(3, 13))
    ):
        # A definitive verify failure without a status is FAILED.
        # Status 3 represents cancellation; other terminal statuses are FAILED.
        state = "CANCELLED" if status == 3 else "FAILED"
        old_state = order.state
        payment.status = state
        order.state = state
        payment.save(update_fields=["status"])
        order.save(update_fields=["state"])
        order.shipments.update(state="CANCELLED")
        history(order, order.user, old_state, state)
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
