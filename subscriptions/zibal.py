from datetime import timedelta
from urllib.parse import urlencode, urlsplit

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from artist_merchandise import zibal as gateway

from .entitlements import LISTENING_PLAN_IDS
from .models import Payment, Subscription, SubscriptionPlan

PURPOSE = "SUBSCRIPTION_ZIBAL"


def result_origin(client):
    value = settings.MILIFY_DESKTOP_ORIGIN if client == "desktop" else settings.FRONTEND_URL
    try:
        origin = urlsplit(value)
        if (origin.scheme == "https" and origin.hostname and not origin.username
                and origin.path in ("", "/") and not origin.query and not origin.fragment):
            return f"{origin.scheme}://{origin.netloc}"
    except ValueError:
        pass
    return None


def start(user, plan_id, request_key, client):
    callback = settings.ZIBAL_SUBSCRIPTION_CALLBACK_URL
    if not gateway.enabled(callback) or not result_origin(client):
        raise gateway.GatewayUnavailable()

    with transaction.atomic():
        get_user_model().objects.select_for_update().get(pk=user.pk)
        payments = Payment.objects.filter(user=user, purpose=PURPOSE).select_related("subscription__plan")
        existing = payments.filter(request_key=request_key).first()
        if existing:
            if existing.subscription.plan_id != plan_id:
                raise ValidationError("این شناسهٔ سفارش قبلاً استفاده شده است.")
            return existing

        pending = payments.filter(status="PENDING", subscription__plan_id=plan_id).first()
        if pending:
            return pending

        plan = get_object_or_404(SubscriptionPlan, pk=plan_id, id__in=LISTENING_PLAN_IDS, is_active=True)
        if plan.price <= 0 or plan.duration_days <= 0:
            raise gateway.GatewayUnavailable()
        subscription = Subscription.objects.create(user=user, plan=plan)
        payment = Payment.objects.create(
            user=user, subscription=subscription, amount=plan.price, purpose=PURPOSE, request_key=request_key,
        )

    # The reservation survives gateway timeouts. A second click cannot issue another charge.
    result = gateway.request_gateway(
        "request", callback_url=callback, amount=gateway.rial(payment.amount),
        orderId=str(payment.pk), callbackUrl=f"{callback}?{urlencode({'client': client})}",
    )
    if result["result"] != 100:
        set_terminal(payment, "FAILED")
        return payment

    authority = gateway.positive_number(result.get("trackId"))
    if not authority:
        raise gateway.GatewayUnavailable()
    try:
        payment.authority = authority
        payment.save(update_fields=["authority"])
    except IntegrityError:
        raise gateway.GatewayUnavailable() from None
    return payment


@transaction.atomic
def set_terminal(payment, state):
    payment.status = state
    payment.save(update_fields=["status"])
    payment.subscription.status = "CANCELLED"
    payment.subscription.save(update_fields=["status", "updated_at"])


@transaction.atomic
def verify(payment_id):
    payments = Payment.objects.filter(purpose=PURPOSE)
    user_id = payments.values_list("user_id", flat=True).get(pk=payment_id)
    get_user_model().objects.select_for_update().get(pk=user_id)
    payment = payments.select_for_update().get(pk=payment_id)
    if payment.status != "PENDING" or not payment.authority:
        return payment

    callback = settings.ZIBAL_SUBSCRIPTION_CALLBACK_URL
    result = gateway.request_gateway("verify", callback_url=callback, trackId=int(payment.authority))
    if result["result"] == 201:
        result = gateway.request_gateway("inquiry", callback_url=callback, trackId=int(payment.authority))
    code, status = result["result"], result.get("status")
    if code == 202:
        if status is None or (type(status) is int and status in range(3, 13)):
            set_terminal(payment, "CANCELLED" if status == 3 else "FAILED")
        return payment

    reference = gateway.positive_number(result.get("refNumber"))
    if (code != 100 or type(status) is not int or status != 1 or not reference
            or gateway.positive_number(result.get("amount")) != str(gateway.rial(payment.amount))
            or result.get("orderId") != str(payment.pk)
            or ("trackId" in result and gateway.positive_number(result["trackId"]) != payment.authority)):
        raise gateway.GatewayUnavailable()

    now = timezone.now()
    subscription = payment.subscription
    previous_expiry = Subscription.objects.filter(
        user_id=user_id, plan_id=subscription.plan_id, status="ACTIVE", expires_at__gt=now,
    ).order_by("-expires_at").values_list("expires_at", flat=True).first()
    try:
        payment.status, payment.paid_at, payment.ref_id = "SUCCESS", now, reference
        payment.save(update_fields=["status", "paid_at", "ref_id"])
    except IntegrityError:
        raise gateway.GatewayUnavailable() from None
    subscription.status, subscription.started_at = "ACTIVE", now
    subscription.expires_at = (previous_expiry or now) + timedelta(days=subscription.plan.duration_days)
    subscription.save(update_fields=["status", "started_at", "expires_at", "updated_at"])
    return payment
