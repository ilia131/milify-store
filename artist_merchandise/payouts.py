import os
import re
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from io import BytesIO

from cryptography.fernet import Fernet, MultiFernet
from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.utils import timezone
from PIL import Image
from rest_framework import serializers
from rest_framework.exceptions import APIException

from accounts.models import UserNotification
from live_events.services import audit
from .models import ArtistPayout, RevenueEntry, Store

OPEN = ("PENDING", "APPROVED")
ACTIVE_RETURNS = ("REQUESTED", "UNDER_REVIEW", "APPROVED", "RETURN_IN_TRANSIT", "RECEIVED")


class PayoutUnavailable(APIException):
    status_code = 503
    default_detail = "تنظیمات تسویه در دسترس نیست."


def cipher():
    try:
        return MultiFernet([Fernet(key) for key in os.environ["MILIFY_PAYOUT_FERNET_KEYS"].split(",")])
    except (KeyError, ValueError):
        raise PayoutUnavailable() from None


def minimum():
    try:
        value = Decimal(os.environ["MILIFY_PAYOUT_MINIMUM_TOMAN"])
        if not value.is_finite() or not 0 < value < 10**14 or value % 1:
            raise ValueError
        return value
    except (KeyError, ValueError, InvalidOperation):
        raise PayoutUnavailable() from None


def verify_iban(value):
    iban = "".join(value.upper().split()).translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    if not re.fullmatch(r"IR[0-9]{24}", iban) or int(iban[4:] + "1827" + iban[2:4]) % 97 != 1:
        raise serializers.ValidationError("شمارهٔ شبا معتبر نیست.")
    return iban


def totals(store):
    ledger = RevenueEntry.objects.filter(line__shipment__store=store)
    earned = amount_sum(ledger, "artist_share")
    unsettled = ledger.filter(settlement_status="UNSETTLED")
    released = unsettled.filter(
        Q(artist_share__lt=0) |
        Q(line__shipment__delivered_at__lte=timezone.now() - timedelta(days=7),
          line__shipment__order__state__in=["PAID", "REFUNDED"])
    ).exclude(Q(artist_share__gte=0) & Q(line__shipment__return_requests__state__in=ACTIVE_RETURNS))
    # Existing externally settled ledger rows remain excluded. New manual payments are deducted below.
    eligible = amount_sum(released, "artist_share")
    requests = ArtistPayout.objects.filter(store=store)
    reserved = amount_sum(requests.filter(state__in=OPEN), "amount")
    paid = amount_sum(requests.filter(state="PAID"), "amount")
    return {"earned": earned, "pending_release": max(0, amount_sum(unsettled, "artist_share") - eligible), "available": max(0, eligible - reserved - paid),
            "reserved": reserved, "paid": paid, "net_released": eligible}


def amount_sum(query, field):
    return query.aggregate(value=Sum(field, default=0))["value"]


def record(payout, actor, event, note="", *, notify=True):
    entry = {"event": event, "date": timezone.now().isoformat(), "note": note, "actor": actor.get_username()}
    payout.history = [*payout.history, entry]
    payout.save()
    audit(actor, "artist_payout_" + event.lower(), payout)
    if notify:
        text = {
            "PENDING": "درخواست ثبت شد و در انتظار بررسی است.",
            "APPROVED": "درخواست برای پرداخت دستی تأیید شد.",
            "REJECTED": "درخواست رد شد. " + note,
            "CANCELLED": "درخواست لغو شد.",
            "PAID": "پرداخت دستی توسط مدیریت ثبت شد.",
        }[event]
        UserNotification.objects.create(user_id=payout.store.artist.user_id, title="درخواست تسویه", message=text,
                                        notification_type="artist_store")


@transaction.atomic
def request_payout(store, actor, destination, amount, request_key, note):
    store = Store.objects.select_for_update().get(pk=store.pk)
    prior = ArtistPayout.objects.filter(store=store, request_key=request_key).first()
    if prior:
        if (prior.amount, prior.destination_id, prior.note) != (amount, destination.pk, note):
            raise serializers.ValidationError("این درخواست قبلاً با مقادیر دیگری ثبت شده است.")
        return prior
    if amount < minimum() or amount > totals(store)["available"]:
        raise serializers.ValidationError("مبلغ باید بین حداقل تسویه و موجودی قابل برداشت باشد.")
    payout = ArtistPayout.objects.create(store=store, destination=destination, amount=amount, request_key=request_key, note=note)
    record(payout, actor, "PENDING")
    return payout


def receipt_bytes(upload):
    if upload.size > 4 * 1024 * 1024:
        raise serializers.ValidationError("حجم رسید حداکثر ۴ مگابایت است.")
    try:
        image = Image.open(upload)
        if image.format not in {"PNG", "JPEG", "WEBP"} or max(image.size) > 4000:
            raise ValueError
        output = BytesIO()
        image.convert("RGB").save(output, format="JPEG", quality=85)
        return cipher().encrypt(output.getvalue())
    except (OSError, ValueError, Image.DecompressionBombError):
        raise serializers.ValidationError("تصویر رسید معتبر نیست.") from None


@transaction.atomic
def transition(payout, actor, operation, data):
    Store.objects.select_for_update().get(pk=payout.store_id)
    payout = ArtistPayout.objects.select_for_update().get(pk=payout.pk)
    state = {"approve": "APPROVED", "reject": "REJECTED", "cancel": "CANCELLED", "pay": "PAID"}.get(operation)
    allowed = {"approve": {"PENDING"}, "reject": {"PENDING", "APPROVED"}, "cancel": {"PENDING"}, "pay": {"APPROVED"}}
    if operation == "note":
        record(payout, actor, "INTERNAL", data["note"], notify=False)
        return payout
    if not state or payout.state not in allowed[operation]:
        raise serializers.ValidationError("این تغییر وضعیت مجاز نیست.")
    note = data.get("note", "")
    if operation == "reject" and not note:
        raise serializers.ValidationError("دلیل رد الزامی است.")
    if operation == "pay":
        if data["amount"] != payout.amount or not payout.created_at <= data["paid_at"] <= timezone.now():
            raise serializers.ValidationError("مبلغ کامل و زمان معتبر پرداخت لازم است.")
        payout.paid_at = data["paid_at"]
        payout.bank_reference = data["bank_reference"]
        if "receipt" in data:
            payout.encrypted_receipt = receipt_bytes(data["receipt"])
    if operation in {"approve", "pay"}:
        ledger = totals(payout.store)
        if ledger["net_released"] < ledger["paid"] + ledger["reserved"]:
            raise serializers.ValidationError("ماندهٔ تسویه تغییر کرده است. وضعیت درخواست‌ها را بررسی کنید.")
    payout.state, payout.decision_note = state, note
    try:
        with transaction.atomic():
            record(payout, actor, state, note)
    except IntegrityError:
        raise serializers.ValidationError("مرجع بانکی قبلاً ثبت شده است.") from None
    return payout
