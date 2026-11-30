from io import BytesIO
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from artist_merchandise import models as m
from artist_merchandise.services import checkout, pay_wallet
from artists.models import Artist
from live_events.models import FinanceAudit
from subscriptions.models import Wallet

User = get_user_model()


class AdminTests(TestCase):
    def setUp(self):
        self.password = "local-test-password-only-77"
        self.manager = self.user("manager", "ORDER_MANAGER")
        self.support = self.user("support", "SUPPORT")
        self.catalog = self.user("catalog", "PRODUCT_MANAGER")
        self.buyer = self.user("buyer")
        self.root = User.objects.create_superuser("root@example.test", self.password, username="root")
        self.client = APIClient()

    def user(self, name, role=None):
        user = User.objects.create_user(f"{name}@example.test", self.password, username=name, is_staff=bool(role))
        if role:
            user.groups.add(Group.objects.get_or_create(name=role)[0])
        return user

    def login(self, user):
        self.client.credentials()
        response = self.client.post("/api/store-admin/login/", {"email": user.email, "password": self.password})
        self.assertEqual(response.status_code, 200, response.data)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + response.data["access"])
        return response.data

    def fixture(self):
        artist = Artist.objects.create(user=self.catalog, artistname="Fixture")
        store = m.Store.objects.create(artist=artist, name="Fixture")
        category = m.Category.objects.create(code="fixture", name="Fixture")
        product = m.Product.objects.create(store=store, category=category, title="Fixture", slug="fixture", state="APPROVED", active=True)
        variant = m.Variant.objects.create(product=product, sku="fixture", stock=4, original_price=100,
            selling_price=100, cost_price=20, artist_estimated_profit=80, active=True)
        order = checkout(self.buyer, uuid4(), [{"variant": variant.pk, "quantity": 1}], {"recipient": "Snapshot", "phone": "09120000000"})
        Wallet.objects.update_or_create(user=self.buyer, defaults={"balance": 1000})
        pay_wallet(self.buyer, order.pk)
        return product, order

    def test_admin_session_scope_refresh_logout_and_revocation(self):
        ordinary = self.client.post("/api/store-admin/login/", {"email": self.buyer.email, "password": self.password})
        self.assertEqual(ordinary.status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + str(RefreshToken.for_user(self.manager).access_token))
        self.assertEqual(self.client.get("/api/store-admin/session/").status_code, 401)
        tokens = self.login(self.manager)
        self.assertIn("shipping", self.client.get("/api/store-admin/session/").data["capabilities"])
        renewed = self.client.post("/api/store-admin/refresh/", {"refresh": tokens["refresh"]})
        self.assertEqual(renewed.status_code, 200, renewed.data)
        self.assertEqual(self.client.post("/api/store-admin/session/", {"refresh": renewed.data["refresh"]}).status_code, 204)
        self.assertEqual(self.client.post("/api/store-admin/refresh/", {"refresh": renewed.data["refresh"]}).status_code, 401)
        self.manager.groups.clear()
        self.assertEqual(self.client.get("/api/store-admin/session/").status_code, 403)

    def test_create_customer_artist_and_product(self):
        self.login(self.root)
        response = self.client.post("/api/store-admin/users/", {
            "username": "created", "email": "created@example.test", "password": self.password,
            "is_superuser": True, "is_active": True, "first_name": "Created",
        })
        self.assertEqual(response.status_code, 201, response.data)
        customer = User.objects.get(pk=response.data["id"])
        self.assertTrue(customer.check_password(self.password))
        self.assertFalse(customer.is_superuser)
        self.assertNotIn("password", response.data)
        self.assertEqual(self.client.patch(f"/api/store-admin/users/{customer.pk}/", {"last_name": "Edited"}).status_code, 200)
        self.assertEqual(self.client.get("/api/store-admin/users/?search=created").data["count"], 1)
        self.login(self.catalog)
        artist = self.client.post("/api/store-admin/artists/", {"user": customer.pk, "artistname": "Created Artist"})
        self.assertEqual(artist.status_code, 201, artist.data)
        store = self.client.post("/api/store-admin/stores/", {"artist": artist.data["id"], "name": "Shop", "active": True})
        self.assertEqual(store.status_code, 201, store.data)
        category = self.client.post("/api/store-admin/categories/", {"code": "created", "name": "Created", "active": True})
        self.assertEqual(category.status_code, 201, category.data)
        product = self.client.post("/api/store-admin/products/", {
            "store": store.data["id"], "category": "created", "title": "Created Product", "slug": "created", "state": "APPROVED",
        })
        self.assertEqual(product.status_code, 201, product.data)
        self.assertEqual(product.data["state"], "DRAFT")
        path = f"/api/store-admin/products/{product.data['id']}/"
        self.assertEqual(self.client.post(path + "publication/", {"state": "APPROVED"}).status_code, 400)
        variant = self.client.post("/api/store-admin/variants/", {
            "product": product.data["id"], "sku": "CREATED", "stock": 4,
            "original_price": 100, "selling_price": 90, "cost_price": 50, "artist_estimated_profit": 40, "active": True,
        })
        self.assertEqual(variant.status_code, 201, variant.data)
        image = BytesIO()
        Image.new("RGB", (3, 3)).save(image, "PNG")
        result = self.client.post("/api/store-admin/images/", {
            "product": product.data["id"], "position": 0,
            "image": SimpleUploadedFile("fixture.png", image.getvalue(), "image/png"),
        }, format="multipart")
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(self.client.patch(f"/api/store-admin/variants/{variant.data['id']}/", {"stock": 8}, format="json").status_code, 200)
        self.assertEqual(self.client.get(path + "changes/").data["count"], 2)

        self.assertEqual(self.client.post(path + "publication/", {"state": "APPROVED"}).status_code, 200)
        self.assertEqual(self.client.get("/api/artist-merchandise/?search=created").data["count"], 1)
        self.assertEqual(self.client.patch("/api/store-admin/categories/created/", {"active": False}).status_code, 200)
        self.assertEqual(self.client.get("/api/artist-merchandise/").data["count"], 0)
        self.assertTrue(FinanceAudit.objects.filter(action="store_admin_publish_approved").exists())

    def test_order_address_note_and_financial_boundaries(self):
        product, order = self.fixture()
        path = f"/api/store-admin/orders/{order.pk}/"
        self.login(self.support)
        self.assertNotIn("address", self.client.get(path).data)
        self.assertEqual(self.client.get("/api/store-admin/payments/").status_code, 403)
        self.assertEqual(self.client.post(path + "refund/").status_code, 403)
        self.login(self.manager)
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["address"]["recipient"], "Snapshot")
        self.assertEqual(response.data["item_count"], 1)
        shipment = order.shipments.get()
        result = self.client.post(f"/api/store-admin/shipping/{shipment.pk}/transition/", {"state": "PROCESSING"})
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(self.client.post(path + "note/", {"note": "private note"}).status_code, 204)
        self.assertIn("ADMIN_NOTE", [row["current"] for row in self.client.get(path + "timeline/").data["results"]])
        self.client.force_authenticate(self.buyer)
        response = self.client.get(f"/api/orders/{order.pk}/tracking/")
        self.assertNotIn("ADMIN_NOTE", [row["current"] for row in response.data["results"]])
        self.client.force_authenticate(None)
        self.login(self.root)
        self.assertEqual(self.client.get("/api/store-admin/payments/").data["count"], 1)
        self.assertEqual(self.client.get("/api/store-admin/finance/").data["count"], 1)
        self.assertEqual(self.client.get("/api/store-admin/dashboard/").data["cards"]["orders"], 1)
        self.assertEqual(self.client.post("/api/store-admin/commissions/", {
            "platform_percent": "10.5", "description": "Test", "effective_at": timezone.now().isoformat(),
        }).status_code, 201)
        self.assertEqual(m.RevenueEntry.objects.count(), 1)
