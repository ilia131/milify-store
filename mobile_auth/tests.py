from datetime import timedelta
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import OTPChallenge, VerifiedMobile
from .service import OTPLimited, OTPService, OTPUnavailable, normalize_mobile


NUMBER = "+989121234567"
IP = "192.0.2.1"


class MobileOTPTests(APITestCase):
    def test_normalization_and_invalid_input(self):
        self.assertEqual(normalize_mobile("۰۹۱۲ ۱۲۳ ۴۵۶۷"), NUMBER)
        self.assertEqual(normalize_mobile(NUMBER), NUMBER)
        for value in ("123", "+982188887777", NUMBER + " ext 3"):
            with self.assertRaises(ValueError):
                normalize_mobile(value)

    @override_settings(MOBILE_OTP_ENABLED=True)
    def test_public_routes_fail_closed_even_with_flag(self):
        for route in ("request-otp", "verify-otp", "register"):
            response = self.client.post(f"/api/auth/mobile/{route}/", {"number": NUMBER, "code": "000000"})
            self.assertEqual(response.status_code, 503)
            self.assertFalse(response.cookies)
            self.assertNotIn("access", response.data)
        with self.assertRaises(OTPUnavailable):
            OTPService().issue(NUMBER, IP)
        self.assertFalse(OTPChallenge.objects.exists())
        self.assertFalse(VerifiedMobile.objects.exists())

    def test_verified_number_unique(self):
        User = get_user_model()
        first = User.objects.create_user(email="first@example.test", username="first", password="local-test")
        second = User.objects.create_user(email="second@example.test", username="second", password="local-test")
        VerifiedMobile.objects.create(user=first, number=normalize_mobile(NUMBER))
        with self.assertRaises(IntegrityError), transaction.atomic():
            VerifiedMobile.objects.create(user=second, number=normalize_mobile("09121234567"))

    @override_settings(MOBILE_OTP_ENABLED=True)
    @patch("mobile_auth.service.get_approved_provider")
    def test_expiry_resend_attempts_and_replay(self, factory):
        provider = factory.return_value = Mock()
        service = OTPService()
        challenge = service.issue(NUMBER, IP)
        code = provider.send.call_args.kwargs["code"]
        wrong = "000000" if code != "000000" else "000001"
        with self.assertRaises(OTPLimited):
            service.issue(NUMBER, IP)
        for _ in range(5):
            self.assertIsNone(service.verify(challenge, wrong, IP))
        self.assertEqual(OTPChallenge.objects.get(pk=challenge).failures, 5)
        self.assertIsNone(service.verify(challenge, code, IP))
        now = timezone.now()
        OTPChallenge.objects.filter(pk=challenge).update(issued_at=now-timedelta(minutes=6), expires_at=now)
        self.assertIsNone(service.verify(challenge, code, IP))
        new_challenge = service.issue(NUMBER, IP)
        new_code = provider.send.call_args.kwargs["code"]
        self.assertNotEqual(challenge, new_challenge)
        self.assertIsNone(service.verify(challenge, code, IP))
        self.assertEqual(service.verify(str(new_challenge), new_code, IP), NUMBER)
        self.assertIsNone(service.verify(new_challenge, new_code, IP))
        self.assertFalse(VerifiedMobile.objects.exists())

    @override_settings(MOBILE_OTP_ENABLED=True)
    @patch("mobile_auth.service.get_approved_provider")
    def test_number_and_ip_quotas_and_delivery_failure(self, factory):
        provider = factory.return_value = Mock()
        service = OTPService()
        provider.send.side_effect = RuntimeError("unavailable")
        for _ in range(5):
            with self.assertRaises(OTPUnavailable):
                service.issue(NUMBER, IP)
            row = OTPChallenge.objects.get()
            self.assertFalse(row.delivered)
            self.assertIsNone(service.verify(row.pk, provider.send.call_args.kwargs["code"], IP))
            OTPChallenge.objects.update(issued_at=timezone.now()-timedelta(minutes=2))
        with self.assertRaises(OTPLimited):
            service.issue(NUMBER, "192.0.2.2")
        for suffix in range(15):
            with self.assertRaises(OTPUnavailable):
                service.issue(f"+9891212346{suffix:02}", IP)
        with self.assertRaises(OTPLimited):
            service.issue("+989121234699", IP)

    def test_existing_email_login_and_refresh(self):
        get_user_model().objects.create_user(email="login@example.test", username="login", password="local-test-password")
        response = self.client.post("/api/jwt/create/", {"email": "login@example.test", "password": "local-test-password"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.cookies)
        self.assertIn("refresh", response.cookies)
        refresh = self.client.post("/api/jwt/refresh/", {"refresh": response.data["refresh"]})
        self.assertEqual(refresh.status_code, 200)
        self.assertIn("access", refresh.data)
