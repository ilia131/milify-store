import secrets
import unicodedata
import uuid
from datetime import timedelta
from ipaddress import ip_address

import phonenumbers
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from phonenumbers import NumberParseException, PhoneNumberType

from .models import OTPChallenge, OTPLimit
from .providers import get_approved_provider


class OTPUnavailable(Exception):
    pass


class OTPLimited(Exception):
    pass


def normalize_mobile(value):
    if not isinstance(value, str) or len(value) > 64:
        raise ValueError("Invalid mobile number.")
    value = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in value.strip())
    if not value or any(c not in "0123456789+ -()" for c in value):
        raise ValueError("Invalid mobile number.")
    try:
        parsed = phonenumbers.parse(value, "IR")
    except NumberParseException as exc:
        raise ValueError("Invalid mobile number.") from exc
    if not phonenumbers.is_valid_number(parsed) or phonenumbers.number_type(parsed) not in (
        PhoneNumberType.MOBILE, PhoneNumberType.FIXED_LINE_OR_MOBILE,
    ):
        raise ValueError("Invalid mobile number.")
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


def approved_provider():
    if not settings.MOBILE_OTP_ENABLED:
        raise OTPUnavailable()
    provider = get_approved_provider()
    if provider is None:
        raise OTPUnavailable()
    return provider


def digest(challenge_id, code):
    return salted_hmac("mobile-auth.otp.v1", f"{challenge_id}:{code}", algorithm="sha256").hexdigest()


def quota(scope, value, now, limit):
    key = salted_hmac("mobile-auth.limit.v1", f"{scope}:{value}", algorithm="sha256").hexdigest()
    row, _ = OTPLimit.objects.select_for_update().get_or_create(key=key, defaults={"window_start": now})
    if now >= row.window_start + timedelta(hours=1):
        row.window_start, row.count = now, 0
    if row.count >= limit:
        raise OTPLimited()
    row.count += 1
    row.save(update_fields=["window_start", "count"])


class OTPService:
    ttl = timedelta(minutes=5)
    resend_after = timedelta(seconds=60)
    max_failures = 5

    def issue(self, number, ip):
        provider = approved_provider()
        number = normalize_mobile(number)
        ip = str(ip_address(ip))
        code = f"{secrets.randbelow(1_000_000):06d}"
        challenge_id = uuid.uuid4()
        with transaction.atomic():
            quota("send-ip", ip, timezone.now(), 20)
        with transaction.atomic():
            now = timezone.now()
            quota("send-number", number, now, 5)
            existing = OTPChallenge.objects.select_for_update().filter(number=number).first()
            if existing:
                if now < existing.issued_at + self.resend_after:
                    raise OTPLimited()
                existing.delete()
            OTPChallenge.objects.create(id=challenge_id, number=number, digest=digest(challenge_id, code),
                                        issued_at=now, expires_at=now + self.ttl)
        try:
            provider.send(number=number, code=code)
        except Exception as exc:
            raise OTPUnavailable() from exc
        if not OTPChallenge.objects.filter(pk=challenge_id, expires_at__gt=timezone.now()).update(delivered=True):
            raise OTPUnavailable()
        return challenge_id

    def verify(self, challenge_id, code, ip):
        approved_provider()
        ip = str(ip_address(ip))
        with transaction.atomic():
            now = timezone.now()
            quota("verify-ip", ip, now, 60)
            try:
                challenge_id = uuid.UUID(str(challenge_id))
            except ValueError:
                return None
            if not isinstance(code, str) or len(code) != 6 or not code.isascii() or not code.isdecimal():
                return None
            challenge = OTPChallenge.objects.select_for_update().filter(pk=challenge_id).first()
            now = timezone.now()
            if not challenge or not challenge.delivered or challenge.consumed_at or now >= challenge.expires_at:
                return None
            if challenge.failures >= self.max_failures:
                return None
            if not constant_time_compare(challenge.digest, digest(challenge_id, code)):
                challenge.failures += 1
                challenge.save(update_fields=["failures"])
                return None
            challenge.consumed_at = now
            challenge.save(update_fields=["consumed_at"])
            return challenge.number
