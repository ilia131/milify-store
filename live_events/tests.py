from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import close_old_connections
from django.test import TransactionTestCase, skipUnlessDBFeature
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from artists.models import Artist
from subscriptions.models import Wallet, WalletTransaction
from .models import CommissionPolicy, FinanceAudit, LiveEvent, Ticket
from .services import reserve


class EventTests(TransactionTestCase):
    def setUp(self):
        users = get_user_model().objects
        self.owner = users.create_user(email="owner@example.test", username="owner", password="local-only")
        self.buyer = users.create_user(email="buyer@example.test", username="buyer", password="local-only")
        self.admin = users.create_superuser(email="admin@example.test", username="admin", password="local-only")
        self.artist = Artist.objects.create(user=self.owner, artistname="Owner")
        now = timezone.now()
        self.data = dict(title="Event", capacity=2, price="101", timezone="Asia/Tehran",
                         sales_start=now-timedelta(hours=1), sales_end=now+timedelta(hours=1),
                         starts_at=now+timedelta(hours=2), ends_at=now+timedelta(hours=3),
                         refundable_until=now+timedelta(hours=1))
        self.event = LiveEvent.objects.create(artist=self.artist, state="SALES_OPEN", **self.data)
        self.client = APIClient()
        self.client.force_authenticate(self.buyer)

    def order(self):
        result = self.client.post(f"/api/live-events/{self.event.pk}/reserve/",
                                  {"request_key": uuid4(), "quantity": 1})
        self.assertEqual(result.status_code, 201, result.data)
        return f"/api/tickets/{result.data['id']}/"

    def test_owner_and_publication(self):
        self.client.force_authenticate(self.owner)
        result = self.client.post("/api/live-events/", self.data)
        self.assertEqual(result.status_code, 201, result.data)
        url = f"/api/live-events/{result.data['id']}/"
        self.client.force_authenticate(self.buyer)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.post(url+"state/", {"state": "PUBLISHED"}).status_code, 403)
        self.client.force_authenticate(self.admin)
        for state in ("PUBLISHED", "SALES_OPEN", "SALES_CLOSED"):
            self.assertEqual(self.client.post(url+"state/", {"state": state}).status_code, 200)
        self.client.force_authenticate(self.buyer)
        self.assertEqual(self.client.patch(url, {"title": "Other"}).status_code, 403)

    def test_wallet_commission_refund_and_idempotency(self):
        Wallet.objects.update_or_create(user=self.buyer, defaults={"balance": 300})
        first = self.order()
        for _ in range(2):
            result = self.client.post(first+"pay-wallet/")
            self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(Ticket.objects.count(), 1)
        self.assertEqual(self.event.orders.get().platform_amount, 50)
        second = self.order()
        CommissionPolicy.objects.create(platform_percent=30, changed_by=self.admin,
                                        effective_at=timezone.now(), note="Test")
        self.assertEqual(self.client.post(second+"pay-wallet/").status_code, 200)
        self.assertEqual(sorted(self.event.orders.values_list("platform_amount", flat=True)), [30, 50])
        self.assertEqual(self.client.post(first+"refund/").status_code, 403)
        self.client.force_authenticate(self.admin)
        for _ in range(2):
            self.assertEqual(self.client.post(first+"refund/").status_code, 200)
        self.assertEqual(Wallet.objects.get(user=self.buyer).balance, 199)
        self.assertEqual(WalletTransaction.objects.filter(wallet__user=self.buyer).count(), 3)
        self.assertTrue(FinanceAudit.objects.filter(action="wallet_refund").exists())
        revenue = self.client.get("/api/live-event-revenue/")
        self.assertEqual(revenue.data["results"][0]["milify"], "30")

    def test_bank_intents_never_credit_or_issue(self):
        order = self.order()
        first = self.client.post(order+"pay-bank/")
        self.assertEqual(first.status_code, 202, first.data)
        self.assertEqual(first.data, self.client.post(order+"pay-bank/").data)
        body = {"amount": 1000, "request_key": uuid4()}
        topup = self.client.post("/api/wallet/top-up/", body)
        self.assertEqual(topup.status_code, 202)
        self.assertEqual(topup.data, self.client.post("/api/wallet/top-up/", body).data)
        for _ in range(2):
            self.assertEqual(self.client.post("/api/payments/callback/", {"status": "SUCCESS"}).status_code, 503)
        self.assertFalse(Ticket.objects.exists())
        self.assertFalse(WalletTransaction.objects.exists())

    def test_expiry_frees_capacity(self):
        self.order()
        self.order()
        with self.assertRaises(ValidationError):
            reserve(self.buyer, self.event.pk, uuid4(), 1)
        self.event.orders.update(expires_at=timezone.now()-timedelta(seconds=1))
        self.order()

    @skipUnlessDBFeature("has_select_for_update")
    def test_concurrent_last_seat(self):
        self.event.capacity = 1
        self.event.save(update_fields=["capacity"])
        barrier = Barrier(2)
        def attempt(user):
            close_old_connections()
            try:
                barrier.wait(timeout=5)
                reserve(user, self.event.pk, uuid4(), 1)
                return True
            except ValidationError:
                return False
            finally:
                close_old_connections()
        with ThreadPoolExecutor(2) as executor:
            self.assertEqual(sorted(executor.map(attempt, [self.owner, self.buyer])), [False, True])


    def test_ticket_admission_is_single_use(self):
        Wallet.objects.update_or_create(user=self.buyer, defaults={"balance": 101})
        order = self.order()
        result = self.client.post(order + "pay-wallet/")
        self.assertEqual(result.status_code, 200)
        token = result.data["tickets"][0]["token"]
        entry = f"/api/tickets/redeem/{token}/"
        self.assertEqual(self.client.post(entry).status_code, 403)
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.post(entry).status_code, 400)
        self.event.starts_at = timezone.now() - timedelta(minutes=1)
        self.event.save(update_fields=["starts_at"])
        self.assertEqual(self.client.post(entry).status_code, 200)
        self.assertEqual(self.client.post(entry).status_code, 400)

    def test_commission_admin_permission(self):
        self.client.force_login(self.buyer)
        path = "/admin/live_events/commissionpolicy/add/"
        self.assertNotEqual(self.client.get(path).status_code, 200)
        self.client.force_login(self.admin)
        result = self.client.post(path, {
            "platform_percent": "30", "effective_at_0": "2025-01-01",
            "effective_at_1": "00:00:00", "note": "Audited change", "_save": "Save",
        })
        self.assertEqual(result.status_code, 302)
        policy = CommissionPolicy.objects.get()
        self.assertEqual(policy.changed_by, self.admin)
        self.assertTrue(FinanceAudit.objects.filter(action="commission_changed", reference=str(policy.pk)).exists())

    @skipUnlessDBFeature("has_select_for_update")
    def test_concurrent_wallet_debits_do_not_overspend(self):
        from .services import pay_wallet

        Wallet.objects.update_or_create(user=self.buyer, defaults={"balance": 101})
        other = LiveEvent.objects.create(artist=self.artist, state="SALES_OPEN", **self.data)
        orders = [reserve(self.buyer, event.pk, uuid4(), 1) for event in [self.event, other]]
        barrier = Barrier(2)

        def attempt(order):
            close_old_connections()
            try:
                barrier.wait(timeout=5)
                pay_wallet(self.buyer, order.pk)
                return True
            except ValidationError:
                return False
            finally:
                close_old_connections()

        with ThreadPoolExecutor(2) as executor:
            self.assertEqual(sorted(executor.map(attempt, orders)), [False, True])
        self.assertEqual(Ticket.objects.count(), 1)
        self.assertEqual(Wallet.objects.get(user=self.buyer).balance, 0)

    def test_admin_event_actions_and_revenue_permissions(self):
        event = LiveEvent.objects.create(artist=self.artist, **self.data)
        path = "/admin/live_events/liveevent/"
        report = "/admin/live_events/ticketorder/revenue/"
        self.client.force_authenticate(None)
        self.client.force_login(self.admin)
        for action, expected in [
            ("transition_rejected", "REJECTED"),
            ("transition_draft", "DRAFT"),
            ("transition_published", "PUBLISHED"),
        ]:
            response = self.client.post(path, {
                "action": action, "_selected_action": str(event.pk), "index": 0,
            })
            self.assertEqual(response.status_code, 302)
            event.refresh_from_db()
            self.assertEqual(event.state, expected)
        self.assertEqual(FinanceAudit.objects.filter(reference=event.pk).count(), 3)
        self.assertContains(self.client.get(report), "Net ticket revenue")
        self.buyer.is_staff = True
        self.buyer.save(update_fields=["is_staff"])
        self.client.force_login(self.buyer)
        self.assertEqual(self.client.get(report).status_code, 403)

    def test_admin_refund_audit_and_ledger_constraint(self):
        from django.db import IntegrityError, transaction

        Wallet.objects.update_or_create(user=self.buyer, defaults={"balance": 101})
        url = self.order()
        result = self.client.post(url + "pay-wallet/")
        self.assertEqual(result.status_code, 200)
        order_id = result.data["id"]
        self.client.force_authenticate(None)
        self.client.force_login(self.admin)
        for _ in range(2):
            response = self.client.post("/admin/live_events/ticketorder/", {
                "action": "refund_orders", "_selected_action": order_id, "index": 0,
            })
            self.assertEqual(response.status_code, 302)
        entries = WalletTransaction.objects.filter(ticket_order_id=order_id, transaction_type="REFUND")
        self.assertEqual(entries.count(), 1)
        self.assertEqual(FinanceAudit.objects.filter(action="wallet_refund", reference=order_id).count(), 1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            WalletTransaction.objects.create(wallet=entries.get().wallet, ticket_order_id=order_id,
                                             transaction_type="REFUND", amount=101)
