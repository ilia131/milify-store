from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from cryptography.fernet import Fernet
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import close_old_connections
from django.test import TransactionTestCase
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import UserNotification
from artists.models import Artist
from live_events.models import FinanceAudit
from store_admin.access import AdminLoginSerializer
from .models import ArtistBankAccount, ArtistPayout, Category, Order, OrderLine, Product, RevenueEntry, Shipment, Store, Variant


class PayoutTests(TransactionTestCase):
    artist_api = "/api/artist/store/"
    admin_api = "/api/store-admin/artist-payouts/"

    def setUp(self):
        secret = patch.dict("os.environ", {
            "MILIFY_PAYOUT_FERNET_KEYS": Fernet.generate_key().decode(), "MILIFY_PAYOUT_MINIMUM_TOMAN": "100",
        })
        secret.start()
        self.addCleanup(secret.stop)
        users = get_user_model()
        self.owner = users.objects.create_user(email="artist@example.test", username="artist")
        self.other = users.objects.create_user(email="other@example.test", username="other")
        manager = users.objects.create_superuser(email="manager@example.test", username="manager", password="test")
        self.store = Store.objects.create(artist=Artist.objects.create(user=self.owner, artistname="Artist"), name="Store")
        Store.objects.create(artist=Artist.objects.create(user=self.other, artistname="Other"), name="Other Store")
        category, _ = Category.objects.get_or_create(code="PAYOUT_TEST", defaults={"name": "Payout"})
        product = Product.objects.create(store=self.store, category=category, title="Payout", slug="payout")
        variant = Variant.objects.create(product=product, sku="payout", original_price=1000, selling_price=1000,
                                         cost_price=0, artist_estimated_profit=1000)
        order = Order.objects.create(user=self.other, request_key=uuid4(), request_digest="fixture", address={},
                                     total=1000, state="PAID", expires_at=timezone.now())
        shipment = Shipment.objects.create(order=order, store=self.store, price=0, method="fixture", state="DELIVERED",
                                           delivered_at=timezone.now()-timedelta(days=8))
        line = OrderLine.objects.create(shipment=shipment, variant=variant, quantity=1, product_title="Payout", sku="payout",
                                        attributes={}, original_price=1000, selling_price=1000, cost_price=0, artist_estimated_profit=1000)
        RevenueEntry.objects.create(line=line, kind="SALE", gross=1000, cost=0, profit=1000, platform_percent=0,
                                    platform_share=0, artist_share=1000)
        self.artist = APIClient()
        self.artist.force_authenticate(self.owner)
        self.admin = APIClient()
        self.admin.credentials(HTTP_AUTHORIZATION="Bearer " + str(AdminLoginSerializer.get_token(manager).access_token))
        number = "0" * 21 + "1"
        checksum = 98 - int(number + "182700") % 97
        self.iban = "IR" + str(checksum).zfill(2) + number
        account = self.artist.post(self.artist_api+"payout-accounts/", {"iban": self.iban, "holder": "Fixture"}, format="json")
        self.assertEqual(account.status_code, 201, account.data)
        self.account = account.data["id"]

    def submit(self, amount=500, key=None, client=None):
        return (client or self.artist).post(self.artist_api+"payouts/", {
            "amount": amount, "destination": self.account, "request_key": str(key or uuid4()),
        }, format="json")

    def balance(self):
        return self.artist.get(self.artist_api+"payout-balance/").data

    def test_encryption_reservation_idempotency_cancel_and_ownership(self):
        self.assertNotIn(self.iban, ArtistBankAccount.objects.get(pk=self.account).encrypted_iban)
        self.assertEqual(self.artist.post(self.artist_api+"payout-accounts/", {"iban": "IR00", "holder": "Fixture"}, format="json").status_code, 400)
        key = uuid4()
        result = self.submit(700, key)
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(self.submit(700, key).data["reference"], result.data["reference"])
        self.assertEqual(ArtistPayout.objects.count(), 1)
        self.assertEqual(self.balance()["available"], "300")
        self.assertEqual(self.submit(400).status_code, 400)
        url = self.artist_api+"payouts/"+result.data["reference"]+"/cancel/"
        outsider = APIClient()
        outsider.force_authenticate(self.other)
        self.assertEqual(outsider.post(url).status_code, 404)
        self.assertEqual(self.submit(client=outsider).status_code, 404)
        self.assertEqual(self.artist.post(url).status_code, 200)
        self.assertEqual(self.artist.post(url).status_code, 400)
        self.assertEqual(self.balance()["available"], "1000")

    def test_admin_review_receipt_and_exact_payment(self):
        result = self.submit()
        self.assertEqual(result.status_code, 201, result.data)
        url = self.admin_api+result.data["reference"]+"/"
        self.assertNotIn("iban", self.admin.get(self.admin_api).data["results"][0])
        self.assertEqual(self.admin.get(url).data["iban"], self.iban)
        payment = {"operation": "pay", "amount": 500, "paid_at": timezone.now().isoformat(), "bank_reference": "FIXTURE-1"}
        self.assertIn(self.artist.post(url, {"operation": "approve"}, format="json").status_code, (401, 403))
        self.assertEqual(self.admin.post(url, payment, format="json").status_code, 400)
        self.assertEqual(self.admin.post(url, {"operation": "approve"}, format="json").status_code, 200)
        self.assertEqual(self.artist.post(self.artist_api+"payouts/"+result.data["reference"]+"/cancel/").status_code, 400)
        self.assertEqual(self.admin.post(url, {**payment, "amount": 1}, format="json").status_code, 400)
        image = BytesIO()
        Image.new("RGB", (10, 10)).save(image, "PNG")
        response = self.admin.post(url, {**payment, "paid_at": timezone.now().isoformat(),
            "receipt": SimpleUploadedFile("fixture.png", image.getvalue(), "image/png")}, format="multipart")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(self.admin.get(url+"receipt/").status_code, 200)
        self.assertEqual(self.admin.post(url, payment, format="json").status_code, 400)
        self.assertEqual(self.balance()["paid"], "500")
        self.assertEqual(self.balance()["available"], "500")
        self.assertTrue(FinanceAudit.objects.filter(action="artist_payout_paid").exists())
        self.assertTrue(UserNotification.objects.filter(user=self.owner, notification_type="artist_store", message__contains="پرداخت دستی").exists())

    def test_reject_requires_reason_and_releases_once(self):
        url = self.admin_api+self.submit().data["reference"]+"/"
        self.assertEqual(self.admin.post(url, {"operation": "reject"}, format="json").status_code, 400)
        self.assertEqual(self.admin.post(url, {"operation": "reject", "note": "Fixture"}, format="json").status_code, 200)
        self.assertEqual(self.admin.post(url, {"operation": "approve"}, format="json").status_code, 400)
        self.assertEqual(self.balance()["available"], "1000")

    def test_concurrent_requests_cannot_reserve_same_funds(self):
        barrier = Barrier(2)

        def reserve():
            close_old_connections()
            try:
                client = APIClient()
                client.force_authenticate(self.owner)
                barrier.wait(timeout=5)
                return self.submit(700, client=client).status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            self.assertEqual(sorted(executor.map(lambda _: reserve(), range(2))), [201, 400])
        self.assertEqual(self.balance()["reserved"], "700")
