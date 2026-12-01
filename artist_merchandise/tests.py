from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
from threading import Barrier
from uuid import uuid4
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import close_old_connections
from django.test import TransactionTestCase, override_settings, skipUnlessDBFeature
from django.utils import timezone
from PIL import Image
from requests import Timeout
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from artists.models import Artist
from live_events.models import FinanceAudit
from subscriptions.models import Payment, PlatformRevenue, Wallet, WalletTransaction

from .models import Category, CommissionPolicy, Order, Product, RevenueEntry, Store, Variant, VariantChange
from .services import available, checkout, shipment_transition

ADDRESS = dict(recipient="Test Buyer", phone="09121234567", province="Tehran", city="Tehran",
               address="Private street 1", postal_code="1234567890")


def user(name, **kwargs):
    return get_user_model().objects.create_user(email=f"{name}@example.test", username=name,
                                                password="local-test", **kwargs)


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class MarketplaceTests(TransactionTestCase):
    def setUp(self):
        self.artist_user = user("seller")
        self.buyer = user("buyer")
        self.other = user("other")
        self.admin = user("admin", is_staff=True, is_superuser=True)
        self.store = Store.objects.create(artist=Artist.objects.create(user=self.artist_user, artistname="Seller"),
                                          name="Store", shipping_price=10)
        self.category, _ = Category.objects.get_or_create(code="CLOTHING", defaults={"name": "Clothing"})
        self.product = Product.objects.create(store=self.store, category=self.category, title="Shirt",
                                               slug="shirt", state="APPROVED", active=True)
        self.variant = Variant.objects.create(product=self.product, sku="TEST", original_price=120,
                                              selling_price=100, cost_price=50, artist_estimated_profit=50, stock=1)
        self.client = APIClient()
        self.client.force_authenticate(self.buyer)

    def make_order(self, *variants, key=None):
        payload = {"request_key": str(key or uuid4()), "address": ADDRESS,
                   "items": [{"variant": variant.pk, "quantity": 1} for variant in variants or (self.variant,)]}
        response = self.client.post("/api/orders/", payload, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return f"/api/orders/{response.data['id']}/"

    def test_artist_store_workflow_requires_ownership_and_admin_approval(self):
        path = f"/api/artist-store-products/{self.product.pk}/workflow/"
        self.product.state, self.product.active = "DRAFT", False
        self.product.save()
        self.assertEqual(self.client.post(path, {"operation": "publish"}, format="json").status_code, 404)
        self.client.force_authenticate(self.artist_user)
        self.assertEqual(self.client.post(path, {"operation": "publish"}, format="json").status_code, 400)
        self.assertEqual(self.client.post(path, {"operation": "submit"}, format="json").status_code, 400)
        image = BytesIO()
        Image.new("RGB", (16, 16)).save(image, "PNG")
        images = f"/api/artist-store-products/{self.product.pk}/images/"
        upload = self.client.post(images, {"image": SimpleUploadedFile("cover.png", image.getvalue(), "image/png")}, format="multipart")
        self.assertEqual(upload.status_code, 201, upload.data)
        result = self.client.post(path, {"operation": "submit"}, format="json")
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(result.data["state"], "PENDING")
        self.assertFalse(result.data["active"])
        self.assertEqual(self.client.get(f"/api/artist-merchandise/{self.product.pk}/").status_code, 404)

    def test_seller_report_and_order_detail_do_not_cross_ownership(self):
        self.make_order()
        shipment = self.store.shipment_set.get()
        path = f"/api/artist/store/orders/{shipment.pk}/"
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.get("/api/artist/store/report/").status_code, 404)
        self.client.force_authenticate(self.artist_user)
        report = self.client.get("/api/artist/store/report/")
        self.assertEqual(report.status_code, 200, report.data)
        self.assertEqual(report.data["products"], 1)
        detail = self.client.get(path)
        self.assertEqual(detail.status_code, 200, detail.data)
        self.assertEqual(detail.data["payment_state"], "RESERVED")
        self.assertNotIn("address", detail.data)
        self.assertEqual(self.client.post(path, {"state": "SHIPPED", "tracking": "fixture"}, format="json").status_code, 400)

    def test_catalog_private_fields_and_owner(self):
        result = self.client.get(f"/api/artist-merchandise/{self.product.pk}/")
        self.assertEqual(result.status_code, 200)
        self.assertNotIn("cost_price", result.data["variants"][0])
        self.assertNotIn("artist_estimated_profit", result.data["variants"][0])
        manage = f"/api/artist-store-products/{self.product.pk}/variants/"
        self.assertEqual(self.client.get(manage).status_code, 404)
        self.client.force_authenticate(self.artist_user)
        self.assertEqual(self.client.get(manage).data["results"][0]["cost_price"], "50")

    def test_product_requires_matching_four_prices_and_logs_variant(self):
        self.client.force_authenticate(self.artist_user)
        path = "/api/artist-store-products/"
        form = {"title": "New", "slug": "new", "category": self.category.pk,
                "initial_variant": {"sku": "NEW", "original_price": "150", "selling_price": "100",
                                    "cost_price": "120", "artist_estimated_profit": "-20"}}
        for key in ("original_price", "selling_price", "cost_price", "artist_estimated_profit"):
            incomplete = dict(form, initial_variant={k: v for k, v in form["initial_variant"].items() if k != key})
            self.assertEqual(self.client.post(path, incomplete, format="json").status_code, 400)
        mismatch = dict(form, initial_variant=dict(form["initial_variant"], artist_estimated_profit="20"))
        self.assertEqual(self.client.post(path, mismatch, format="json").status_code, 400)
        result = self.client.post(path, form, format="json")
        self.assertEqual(result.status_code, 201, result.data)
        variant = Variant.objects.get(sku="NEW")
        self.assertTrue(variant.needs_review)
        self.assertEqual(VariantChange.objects.filter(variant=variant).count(), 1)
        self.assertEqual(self.client.patch(f"{path}{result.data['id']}/variants/{variant.pk}/", {"stock": 3}).status_code, 200)
        self.assertEqual(VariantChange.objects.filter(variant=variant).count(), 2)

    @override_settings(ZIBAL_MERCHANT="", ZIBAL_CALLBACK_URL="")
    def test_reservation_idempotency_expiry_and_bank_deferred(self):
        key = uuid4()
        order = self.make_order(key=key)
        self.assertEqual(order, self.make_order(key=key))
        with self.assertRaises(ValidationError):
            checkout(self.other, uuid4(), [{"variant": self.variant.pk, "quantity": 1}], ADDRESS)
        for _ in range(2):
            response = self.client.post(order+"pay/", {"method": "DIRECT_BANK_GATEWAY"})
            self.assertEqual(response.status_code, 503)
            self.assertEqual(self.client.post("/api/merchandise-payments/callback/", {"status": "SUCCESS"}).status_code, 503)
        self.assertFalse(RevenueEntry.objects.exists())
        self.assertFalse(WalletTransaction.objects.exists())
        Order.objects.update(expires_at=timezone.now()-timedelta(seconds=1))
        self.assertEqual(self.client.get(order).data["state"], "EXPIRED")
        self.make_order()

    @override_settings(ZIBAL_MERCHANT="test-only-configuration")
    @patch("artist_merchandise.zibal.requests.post")
    def test_zibal_success_is_verified_and_finalized_once(self, post):
        path = self.make_order()
        order = Order.objects.get()
        post.return_value = Mock(status_code=200)
        post.return_value.json.return_value = {"result": 100, "trackId": 45678901}
        for _ in range(2):
            result = self.client.post(path + "pay/", {"method": "DIRECT_BANK_GATEWAY", "amount": 1})
            self.assertEqual(result.status_code, 202, result.data)
            self.assertEqual(result.data["checkout"], "https://gateway.zibal.ir/start/45678901")
        self.assertEqual(post.call_count, 1)
        self.assertEqual(post.call_args.kwargs["json"]["amount"], 1200)
        self.assertEqual(post.call_args.kwargs["json"]["orderId"], str(order.pk))
        self.assertFalse(post.call_args.kwargs["allow_redirects"])
        self.assertEqual(Payment.objects.filter(purpose="MERCH_ZIBAL", status="PENDING").count(), 1)
        self.assertEqual(self.client.get(path).data["payment_status"], "PROCESSING")
        self.assertEqual(self.client.post(path + "cancel/").status_code, 400)
        self.assertEqual(self.client.post(path + "pay/", {"method": "WALLET"}).status_code, 400)

        Order.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
        self.assertEqual(available(self.variant, timezone.now()), 0)
        post.return_value.json.return_value = {
            "result": 100, "status": 1, "amount": 1200, "refNumber": 987654,
            "orderId": str(order.pk), "trackId": 45678901,
        }
        callback = "/api/payments/zibal/callback/?trackId=45678901&success=0"
        self.client.force_authenticate(None)
        for _ in range(2):
            response = self.client.get(callback)
            self.assertEqual(response.status_code, 200)
        self.assertEqual(post.call_count, 2)
        self.assertEqual(post.call_args.kwargs["json"]["trackId"], 45678901)
        order.refresh_from_db()
        self.variant.refresh_from_db()
        self.assertEqual((order.state, order.payment.ref_id, self.variant.stock), ("PAID", "987654", 0))
        self.assertEqual(RevenueEntry.objects.get().platform_share, 20)
        self.assertFalse(WalletTransaction.objects.exists())

    @override_settings(ZIBAL_MERCHANT="test-only-configuration")
    @patch("artist_merchandise.zibal.requests.post")
    def test_zibal_rejects_mismatches_and_other_users(self, post):
        path = self.make_order()
        order = Order.objects.get()
        post.return_value = Mock(status_code=200)
        post.return_value.json.return_value = {"result": 100, "trackId": 45678902}
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.post(path + "pay/", {"method": "DIRECT_BANK_GATEWAY"}).status_code, 404)
        self.assertEqual(self.client.post(path + "verify-payment/").status_code, 404)
        post.assert_not_called()
        self.client.force_authenticate(self.buyer)
        self.assertEqual(self.client.post(path + "pay/", {"method": "DIRECT_BANK_GATEWAY"}).status_code, 202)
        response = {"result": 100, "status": 1, "amount": 1200, "refNumber": 876543,
                    "orderId": str(order.pk), "trackId": 45678902}
        for wrong in ({"amount": 120}, {"orderId": str(uuid4())}, {"trackId": 999}, {"result": 104},
                      {"refNumber": None}, {"result": 201, "amount": None}):
            post.return_value.json.return_value = {**response, **wrong}
            self.assertEqual(self.client.post(path + "verify-payment/").status_code, 503)
            self.assertFalse(RevenueEntry.objects.exists())
        post.return_value.json.return_value = {"result": 202, "status": 3}
        self.assertEqual(self.client.post(path + "verify-payment/").data["payment_status"], "CANCELLED")
        self.assertEqual(available(self.variant, timezone.now()), 1)

    @override_settings(ZIBAL_MERCHANT="test-only-configuration")
    @patch("artist_merchandise.zibal.requests.post")
    def test_zibal_timeout_does_not_create_or_complete_payment(self, post):
        path = self.make_order()
        post.side_effect = Timeout
        self.assertEqual(self.client.post(path + "pay/", {"method": "DIRECT_BANK_GATEWAY"}).status_code, 503)
        self.assertFalse(Payment.objects.exists())
        post.side_effect = None
        post.return_value = Mock(status_code=200)
        post.return_value.json.return_value = {"result": 100, "trackId": 45678903}
        self.assertEqual(self.client.post(path + "pay/", {"method": "DIRECT_BANK_GATEWAY"}).status_code, 202)
        post.side_effect = Timeout
        self.assertEqual(self.client.post(path + "verify-payment/").status_code, 503)
        self.assertEqual(self.client.get(path).data["payment_status"], "PROCESSING")
        self.assertFalse(RevenueEntry.objects.exists())
        post.side_effect = None
        post.return_value.json.return_value = {"result": 202, "status": 5}
        self.assertEqual(self.client.post(path + "verify-payment/").data["payment_status"], "FAILED")

    def test_wallet_multi_artist_snapshot_and_full_refund(self):
        other_store = Store.objects.create(artist=Artist.objects.create(user=self.other, artistname="Other"), name="Other")
        other_product = Product.objects.create(store=other_store, category=self.category, title="Hat", slug="hat",
                                                state="APPROVED", active=True)
        other_variant = Variant.objects.create(product=other_product, sku="HAT", original_price=90,
                                               selling_price=80, cost_price=20, artist_estimated_profit=60, stock=1)
        path = self.make_order(self.variant, other_variant)
        Variant.objects.filter(pk=self.variant.pk).update(cost_price=75, artist_estimated_profit=25)
        Wallet.objects.create(user=self.buyer, balance=208)
        self.assertEqual(self.client.post(path+"pay/", {"method": "WALLET"}).status_code, 200)
        self.assertEqual(self.client.post(path+"pay/", {"method": "WALLET"}).status_code, 200)
        self.assertEqual(WalletTransaction.objects.count(), 1)
        entries = list(RevenueEntry.objects.order_by("cost"))
        self.assertEqual([(x.cost, x.platform_share, x.artist_share) for x in entries], [(20, 24, 36), (50, 20, 30)])
        self.assertEqual(Wallet.objects.get(user=self.buyer).balance, 0)
        CommissionPolicy.objects.create(platform_percent=30, effective_at=timezone.now(), created_by=self.admin, description="Future sale")
        self.assertEqual(RevenueEntry.objects.filter(platform_percent=40).count(), 2)
        order = Order.objects.get()
        owner_shipment = order.shipments.get(store=self.store)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.get(f"/api/shipping/{owner_shipment.pk}/destination/").status_code, 404)
        self.client.force_authenticate(self.artist_user)
        self.assertEqual(self.client.get(f"/api/shipping/{owner_shipment.pk}/destination/").data["recipient"], ADDRESS["recipient"])
        self.assertEqual(self.client.get("/api/merchandise-revenue/").data["count"], 1)
        self.assertEqual(self.client.post(path+"refund/").status_code, 403)
        for shipment in order.shipments.all():
            seller = shipment.store.artist.user
            for state in ("PROCESSING", "PACKED", "SHIPPED", "DELIVERED", "RETURN_REQUESTED", "RETURNED"):
                actor = self.buyer if state == "RETURN_REQUESTED" else seller
                shipment_transition(actor, shipment.pk, state, tracking="TEST")
        self.client.force_authenticate(self.admin)
        for _ in range(2):
            self.assertEqual(self.client.post(path+"refund/").status_code, 200)
        self.assertEqual(Wallet.objects.get(user=self.buyer).balance, 208)
        self.assertEqual(WalletTransaction.objects.filter(transaction_type="REFUND").count(), 1)
        self.assertEqual(sum(RevenueEntry.objects.values_list("platform_share", flat=True)), 0)
        self.assertEqual(sum(RevenueEntry.objects.values_list("artist_share", flat=True)), 0)
        self.assertEqual(PlatformRevenue.objects.filter(merchandise_entry__isnull=False).count(), 4)
        self.assertEqual(sum(PlatformRevenue.objects.values_list("amount", flat=True)), 0)
        self.assertEqual(FinanceAudit.objects.filter(action="merch_wallet_refund").count(), 1)

    def admin_product_form(self, *, editing=False):
        data = {
            "store": self.store.pk, "category": self.category.pk,
            "title": "Admin sunglasses", "slug": "admin-sunglasses", "description": "Case included",
            "specifications": '{"frame": "metal"}', "weight_grams": "120", "dimensions_cm": '{"width": 15}',
            "state": "APPROVED", "active": "on", "_save": "Save",
            "variants-TOTAL_FORMS": "1", "variants-INITIAL_FORMS": "0",
            "variants-0-sku": "ADMIN-EYEWEAR", "variants-0-attributes": '{"color": "black"}',
            "variants-0-original_price": "120", "variants-0-selling_price": "100",
            "variants-0-cost_price": "50", "variants-0-artist_estimated_profit": "50",
            "variants-0-stock": "3", "variants-0-purchase_limit": "10", "variants-0-active": "on",
            "images-TOTAL_FORMS": "0", "images-INITIAL_FORMS": "0",
        }
        if editing:
            data.update({
                "variants-INITIAL_FORMS": "1", "variants-0-id": self.variant.pk,
                "variants-0-sku": self.variant.sku, "variants-0-previous_stock": self.variant.stock,
                "variants-0-stock": self.variant.stock,
            })
        return data

    def test_admin_creates_and_publishes_to_artist_store_without_private_costs(self):
        self.client.force_login(self.admin)
        path = "/admin/artist_merchandise/product/add/"
        self.assertContains(self.client.get(path), self.store.artist.artistname)
        data = self.admin_product_form()
        bad_data = dict(data, **{"variants-0-artist_estimated_profit": "49"})
        self.assertEqual(self.client.post(path, bad_data).status_code, 200)
        self.assertFalse(Product.objects.filter(slug=data["slug"]).exists())
        image_bytes = BytesIO()
        Image.new("RGB", (2, 2)).save(image_bytes, format="PNG")
        data.update({
            "images-TOTAL_FORMS": "1", "images-0-position": "0",
            "images-0-image": SimpleUploadedFile("eyewear.png", image_bytes.getvalue(), "image/png"),
        })
        response = self.client.post(path, data)
        self.assertEqual(response.status_code, 302)
        product = Product.objects.get(slug=data["slug"])
        self.assertTrue(product.images.get().image.name.endswith("eyewear.png"))
        self.assertEqual(product.store.artist_id, self.store.artist_id)
        variant = product.variants.get()
        self.assertEqual((variant.sku, variant.stock, variant.estimated_profit), ("ADMIN-EYEWEAR", 3, 50))
        self.assertTrue(VariantChange.objects.filter(variant=variant, actor=self.admin).exists())
        self.assertTrue(FinanceAudit.objects.filter(actor=self.admin, action="merch_admin_product_create").exists())

        self.client.logout()
        for query in ({}, {"store": self.store.pk}, {"artist": self.store.artist_id}):
            response = self.client.get("/api/artist-merchandise/", query)
            self.assertEqual(response.status_code, 200)
            row = next(row for row in response.data["results"] if row["id"] == product.pk)
            self.assertNotIn("cost_price", row["variants"][0])
            self.assertNotIn("artist_estimated_profit", row["variants"][0])
        self.assertEqual(self.client.get(f"/api/artist-stores/{self.store.pk}/").status_code, 200)

    def test_admin_product_permissions_and_delegated_draft(self):
        staff = user("catalog_staff", is_staff=True)
        self.client.force_login(staff)
        path = "/admin/artist_merchandise/product/add/"
        self.assertEqual(self.client.post(path, self.admin_product_form()).status_code, 403)
        staff.user_permissions.add(Permission.objects.get(
            content_type__app_label="artist_merchandise", codename="add_product",
        ))
        self.assertEqual(self.client.post(path, self.admin_product_form()).status_code, 302)
        product = Product.objects.get(slug="admin-sunglasses")
        self.assertEqual(product.state, Product.State.DRAFT)
        self.assertFalse(product.active)
        self.assertEqual(self.client.get(f"/api/artist-merchandise/{product.pk}/").status_code, 404)

    def test_admin_rejects_stale_stock_and_edits_preserve_order_snapshots(self):
        path = self.make_order()
        self.client.force_authenticate(None)
        self.client.force_login(self.admin)
        url = f"/admin/artist_merchandise/product/{self.product.pk}/change/"
        data = self.admin_product_form(editing=True)
        for invalid_stock in ({"variants-0-previous_stock": "2"}, {"variants-0-stock": "0"}):
            response = self.client.post(url, dict(data, **invalid_stock))
            self.assertEqual(response.status_code, 200)
        response = self.client.post(url, dict(data, **{
            "variants-0-selling_price": "110", "variants-0-cost_price": "70",
            "variants-0-artist_estimated_profit": "40", "variants-0-stock": "4",
        }))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(VariantChange.objects.filter(
            variant=self.variant, before__stock="1", after__stock="4",
        ).exists())
        CommissionPolicy.objects.create(platform_percent=30, effective_at=timezone.now(), created_by=self.admin)
        self.client.force_authenticate(self.buyer)
        Wallet.objects.create(user=self.buyer, balance=120)
        self.assertEqual(self.client.post(path + "pay/", {"method": "WALLET"}).status_code, 200)
        sale = RevenueEntry.objects.get()
        self.assertEqual((sale.gross, sale.cost, sale.platform_percent, sale.platform_share, sale.artist_share),
                         (100, 50, 40, 20, 30))

    def test_admin_approval_and_new_commission(self):
        Product.objects.filter(pk=self.product.pk).update(state="DRAFT")
        self.client.force_authenticate(None)
        self.client.force_login(self.admin)
        response = self.client.post("/admin/artist_merchandise/product/", {
            "action": "set_approved", "_selected_action": self.product.pk, "index": 0,
        })
        self.assertEqual(response.status_code, 302)
        self.product.refresh_from_db()
        self.assertEqual(self.product.state, "APPROVED")
        self.assertTrue(FinanceAudit.objects.filter(action="merch_product_approved").exists())

        self.client.force_login(self.buyer)
        admin_url = "/admin/artist_merchandise/commissionpolicy/add/"
        self.assertNotEqual(self.client.get(admin_url).status_code, 200)
        self.client.force_login(self.admin)
        response = self.client.post(admin_url, {
            "platform_percent": "30", "effective_at_0": "2025-01-01",
            "effective_at_1": "00:00:00", "description": "Audited change", "_save": "Save",
        })
        self.assertEqual(response.status_code, 302)
        self.client.force_authenticate(self.buyer)
        path = self.make_order()
        Wallet.objects.create(user=self.buyer, balance=120)
        self.assertEqual(self.client.post(path+"pay/", {"method": "WALLET"}).status_code, 200)
        entry = RevenueEntry.objects.get()
        self.assertEqual((entry.platform_percent, entry.platform_share, entry.artist_share), (30, 15, 35))

    @skipUnlessDBFeature("has_select_for_update")
    def test_concurrent_last_sku(self):
        barrier = Barrier(2)

        def attempt(buyer):
            close_old_connections()
            try:
                barrier.wait(timeout=5)
                checkout(buyer, uuid4(), [{"variant": self.variant.pk, "quantity": 1}], ADDRESS)
                return True
            except ValidationError:
                return False
            finally:
                close_old_connections()

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(attempt, [self.buyer, self.other])), [False, True])

    def test_address_tax_invoice_history_and_snapshot(self):
        from .models import TaxPolicy

        fields = {**ADDRESS, "country": "IR", "street": "Main", "number": "12"}
        addresses = "/api/customer-addresses/"
        created = self.client.post(addresses, {"details": fields}, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        self.assertTrue(created.data["is_default"])
        address_id = created.data["id"]
        address_path = f"{addresses}{address_id}/"
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(address_path).status_code, 404)
        self.assertEqual(self.client.patch(address_path, {"details": {"number": "25"}}, format="json").status_code, 404)
        self.client.force_authenticate(self.buyer)
        payload = {"request_key": str(uuid4()), "address_id": address_id, "total": "1",
                   "items": [{"variant": self.variant.pk, "quantity": 1}]}
        quote = self.client.post("/api/cart/quote/", {"items": payload["items"]}, format="json")
        self.assertEqual(quote.data["invoice"]["total"], "120")
        result = self.client.post("/api/orders/", payload, format="json")
        self.assertEqual(result.status_code, 201, result.data)
        path = f"/api/orders/{result.data['id']}/"
        invoice = self.client.get(path+"invoice/").data
        self.assertEqual((invoice["total"], invoice["tax"], invoice["shipping"]), ("120", "10", "10"))
        self.assertEqual(self.client.patch(address_path, {"details": {"number": "25"}}, format="json").status_code, 200)
        self.assertEqual(self.client.post("/api/orders/", payload, format="json").data["address"]["number"], "12")
        self.assertEqual(self.client.delete(address_path).status_code, 204)
        self.assertEqual(self.client.get(path).data["address"]["number"], "12")
        self.client.force_authenticate(None)
        self.client.force_login(self.admin)
        admin_response = self.client.post("/admin/artist_merchandise/taxpolicy/add/", {
            "rate": "20", "effective_at_0": "2025-01-01", "effective_at_1": "00:00:00",
            "note": "Audit tax", "_save": "Save",
        })
        self.assertEqual(admin_response.status_code, 302)
        self.assertTrue(TaxPolicy.objects.filter(rate=20).exists())
        self.client.force_authenticate(self.buyer)
        self.assertEqual(self.client.get(path+"invoice/").data["tax"], "10")
        self.assertEqual(self.client.get(path+"tracking/").data["results"][0]["current"], "RESERVED")
        self.assertEqual(self.client.get("/api/orders/history/").data["count"], 1)
        self.assertEqual(self.client.post(path+"cancel/").status_code, 200)
        fresh = self.client.post("/api/cart/quote/", {"items": payload["items"]}, format="json")
        self.assertEqual(fresh.data["invoice"]["tax"], "20")

    def test_return_quantity_refund_reverses_ledger_and_restocks_once(self):
        self.variant.stock = 2
        self.variant.save(update_fields=["stock"])
        result = self.client.post("/api/orders/", {
            "request_key": str(uuid4()), "address": ADDRESS,
            "items": [{"variant": self.variant.pk, "quantity": 2}],
        }, format="json")
        self.assertEqual(result.status_code, 201, result.data)
        order = Order.objects.get()
        Wallet.objects.create(user=self.buyer, balance=230)
        path = f"/api/orders/{order.pk}/"
        self.assertEqual(self.client.post(path+"pay/", {"method": "WALLET"}).status_code, 200)
        shipment = order.shipments.get()
        for state in ("PROCESSING", "PACKING", "READY_TO_SHIP", "SHIPPED", "IN_TRANSIT", "OUT_FOR_DELIVERY", "DELIVERED"):
            shipment_transition(self.artist_user, shipment.pk, state, tracking="TRACK-001")
        line = shipment.lines.get()
        response = self.client.post("/api/returns/", {
            "shipment_id": shipment.pk, "lines": [{"line": line.pk, "quantity": 1}], "reason": "Wrong size",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        url = f"/api/returns/{response.data['id']}/"
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_authenticate(self.artist_user)
        for state in ("UNDER_REVIEW", "APPROVED"):
            self.assertEqual(self.client.post(url+"transition/", {"state": state}).status_code, 200)
        self.client.force_authenticate(self.buyer)
        self.assertEqual(self.client.post(url+"transition/", {"state": "RETURN_IN_TRANSIT"}).status_code, 200)
        self.client.force_authenticate(self.artist_user)
        self.assertEqual(self.client.post(url+"transition/", {"state": "RECEIVED", "restock": True}).status_code, 200)
        self.assertEqual(self.client.post(url+"transition/", {"state": "REFUNDED"}).status_code, 403)
        self.client.force_authenticate(self.admin)
        for _ in range(2):
            refund = self.client.post(url+"transition/", {"state": "REFUNDED"})
            self.assertEqual(refund.status_code, 200, refund.data)
            self.assertEqual(refund.data["refund_amount"], "110")
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 1)
        self.assertEqual(Wallet.objects.get(user=self.buyer).balance, 110)
        self.assertEqual(WalletTransaction.objects.filter(transaction_type="MERCH_RETURN").count(), 1)
        self.assertEqual(RevenueEntry.objects.get(kind="REFUND").platform_share, -20)
        self.client.force_authenticate(self.buyer)
        timeline = self.client.get(path+"tracking/").data["results"]
        self.assertTrue(any(event["current"] == "SHIPPED" and event["tracking"] == "TRACK-001" for event in timeline))

    def test_store_creation_and_external_failed_payment_stays_unpaid(self):
        Artist.objects.create(user=self.other, artistname="Other Store")
        self.client.force_authenticate(self.other)
        result = self.client.post("/api/artist-stores/", {"name": "New Store", "description": "About"})
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(self.client.post("/api/artist-stores/", {"name": "Second"}).status_code, 400)
        self.assertEqual(self.client.patch(f"/api/artist-stores/{self.store.pk}/", {"name": "Overwrite"}).status_code, 403)
        self.client.force_authenticate(self.buyer)
        path = self.make_order()
        result = self.client.post(path+"pay/", {"method": "TARA"})
        self.assertEqual(result.status_code, 202)
        from subscriptions.models import Payment
        Payment.objects.filter(pk=result.data["payment_id"]).update(status="FAILED")
        self.assertEqual(self.client.post(path+"pay/", {"method": "TARA"}).data["status"], "FAILED")
        self.assertEqual(self.client.post(path+"pay/", {"method": "WALLET"}).status_code, 400)
        self.assertEqual(self.client.get(path).data["state"], "RESERVED")
        self.assertFalse(RevenueEntry.objects.exists())
        self.assertFalse(WalletTransaction.objects.exists())
