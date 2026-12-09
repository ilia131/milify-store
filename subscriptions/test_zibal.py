from datetime import timedelta
from unittest.mock import Mock, patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from requests.exceptions import Timeout
from rest_framework.test import APIClient

from ads.models import Advertisement, Advertiser, Campaign

from .entitlements import LISTENING_PLAN_IDS
from .models import Payment

CALLBACK = "/api/subscriptions/zibal/callback/"
ROOT = "/api/subscriptions/zibal/"
ENTITLEMENT = "/api/subscriptions/listening-entitlement/"


@override_settings(
    ZIBAL_MERCHANT="test-only-placeholder",
    ZIBAL_SUBSCRIPTION_CALLBACK_URL="https://api.example.test" + CALLBACK,
    MILIFY_DESKTOP_ORIGIN="https://desktop.example.test",
    FRONTEND_URL="https://web.example.test",
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
class SubscriptionZibalTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.user = users.create_user(email="member@example.test", username="member")
        self.other = users.create_user(email="other@example.test", username="other")
        self.desktop = APIClient()
        self.desktop.force_authenticate(self.user)
        self.pwa = APIClient()
        self.pwa.force_authenticate(self.user)
        self.provider = self.enterContext(patch("artist_merchandise.zibal.requests.post"))

    def gateway_response(self, **data):
        return Mock(status_code=200, json=Mock(return_value=data))

    def start(self, index=0, client="desktop", authority=456789, key=None):
        self.provider.return_value = self.gateway_response(result=100, trackId=authority)
        active_client = self.desktop if client == "desktop" else self.pwa
        response = active_client.post(ROOT + "checkout/", {
            "client": client, "plan_id": LISTENING_PLAN_IDS[index], "request_key": key or uuid4(), "amount": 1,
        })
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    def settle(self, info, client, authority, **overrides):
        response = {
            "result": 100, "status": 1, "orderId": str(info["id"]),
            "refNumber": authority + 1000, "amount": int(info["amount"]) * 10,
        } | overrides
        self.provider.return_value = self.gateway_response(**response)
        return APIClient().get(CALLBACK, {"client": client, "trackId": authority, "success": "1"})

    def test_verified_purchases_share_entitlement_and_do_not_repeat(self):
        for index, (origin, source, target) in enumerate([
            ("desktop", self.desktop, self.pwa), ("pwa", self.pwa, self.desktop),
        ]):
            with self.subTest(client=origin):
                authority = 123456 + index
                order_key = uuid4()
                before = self.provider.call_count
                order = self.start(index, origin, authority, order_key)
                duplicate = self.start(index, origin, authority)
                self.assertEqual(order["id"], duplicate["id"])
                self.assertEqual(self.provider.call_count, before + 1)
                payload = self.provider.call_args.kwargs["json"]
                self.assertEqual(payload["amount"], (index + 1) * 1_000_000)
                self.assertEqual(payload["orderId"], str(order["id"]))
                self.assertFalse(order["subscription"]["is_active"])
                response = self.settle(order, origin, authority)
                self.assertEqual(response.status_code, 302)
                host = "desktop" if origin == "desktop" else "web"
                self.assertTrue(response.url.startswith(f"https://{host}.example.test/"))
                receipt = target.get(ROOT + f"payments/{order['id']}/").data
                self.assertEqual(receipt["status"], "SUCCESS")
                self.assertEqual(receipt["subscription"]["plan"]["id"], LISTENING_PLAN_IDS[index])
                self.assertTrue(target.get(ENTITLEMENT).data["audio_ad_free"])
                self.settle(order, origin, authority)
                self.assertEqual(self.provider.call_count, before + 2)
                self.assertEqual(source.get(ROOT + f"payments/{order['id']}/").data, receipt)
                self.assertEqual(self.start(index, origin, authority, order_key)["status"], "SUCCESS")

    def test_callback_claim_and_bad_amount_never_activate(self):
        order = self.start()
        self.assertEqual(self.settle(order, "desktop", 456789, amount=1).status_code, 302)
        self.assertEqual(Payment.objects.get(pk=order["id"]).status, "PENDING")
        self.assertFalse(self.desktop.get(ENTITLEMENT).data["audio_ad_free"])
        self.settle(order, "desktop", 456789, result=202, status=3)
        self.assertEqual(Payment.objects.get(pk=order["id"]).status, "CANCELLED")
        self.assertFalse(self.desktop.get(ENTITLEMENT).data["audio_ad_free"])
        self.assertNotEqual(self.start(authority=456790)["id"], order["id"])

    def test_failed_payment_and_ambiguous_network_retry(self):
        order = self.start()
        self.settle(order, "desktop", 456789, result=202, status=4)
        self.assertEqual(Payment.objects.get(pk=order["id"]).status, "FAILED")
        self.provider.side_effect = Timeout()
        response = self.desktop.post(ROOT + "checkout/", {
            "client": "desktop", "plan_id": LISTENING_PLAN_IDS[0], "request_key": uuid4(),
        })
        self.assertEqual(response.status_code, 503)
        count = self.provider.call_count
        pending = self.start()
        self.assertEqual(self.provider.call_count, count)
        self.assertEqual(pending["status"], "PENDING")
        self.assertIsNone(pending["checkout_url"])
        self.assertFalse(self.desktop.get(ENTITLEMENT).data["audio_ad_free"])

    def test_pending_verification_and_already_verified_reconciliation(self):
        order = self.start()
        self.settle(order, "desktop", 456789, result=202, status=-1)
        self.assertEqual(Payment.objects.get(pk=order["id"]).status, "PENDING")
        self.provider.side_effect = [
            self.gateway_response(result=201),
            self.gateway_response(result=100, status=1, orderId=str(order["id"]), amount=1_000_000, refNumber=2323),
        ]
        response = self.desktop.post(ROOT + f"payments/{order['id']}/", {})
        self.assertEqual(response.data["status"], "SUCCESS")
        self.assertTrue(self.provider.call_args.args[0].endswith("/inquiry"))

    def test_payment_receipt_is_private(self):
        order = self.start()
        client = APIClient()
        path = ROOT + f"payments/{order['id']}/"
        self.assertIn(client.get(path).status_code, (401, 403))
        client.force_authenticate(self.other)
        self.assertEqual(client.get(path).status_code, 404)
        self.assertEqual(client.post(path, {}).status_code, 404)

    def test_duo_and_family_filter_player_video_only_and_expire(self):
        now = timezone.now()
        advertiser = Advertiser.objects.create(name="Brand")
        campaign = Campaign.objects.create(
            advertiser=advertiser, name="Campaign", start_at=now - timedelta(days=1),
            end_at=now + timedelta(days=1), status="ACTIVE", budget=1000,
        )
        audio = Advertisement.objects.create(campaign=campaign, title="Between tracks", placement="PLAYER", ad_type="VIDEO")
        visual = Advertisement.objects.create(campaign=campaign, title="Home banner", placement="HOME", ad_type="IMAGE")
        endpoint = "/api/ads/advertisements/"
        self.assertIn(str(audio.pk), {item["id"] for item in self.desktop.get(endpoint).data})
        for index in range(2):
            authority = 456789 + index
            order = self.start(index, authority=authority)
            self.settle(order, "desktop", authority)
            self.assertTrue(self.pwa.get(ENTITLEMENT).data["audio_ad_free"])
            self.assertEqual({item["id"] for item in self.pwa.get(endpoint).data}, {str(visual.pk)})
            self.assertEqual(self.pwa.get(endpoint + f"{audio.pk}/").status_code, 404)
            self.assertEqual(self.pwa.post(endpoint + f"{audio.pk}/impression/", {"session_id": uuid4()}).status_code, 404)
            payment = Payment.objects.get(pk=order["id"])
            payment.subscription.expires_at = now - timedelta(seconds=1)
            payment.subscription.save(update_fields=["expires_at"])
            self.assertFalse(self.pwa.get(ENTITLEMENT).data["audio_ad_free"])
            self.assertIn(str(audio.pk), {item["id"] for item in self.pwa.get(endpoint).data})
