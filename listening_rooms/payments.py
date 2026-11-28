from typing import Protocol

from django.contrib.auth import get_user_model
from django.db import transaction

from subscriptions.models import Payment, Subscription


class PaymentProvider(Protocol):
    """Future adapters must verify server-to-server before any activation."""

    def create_checkout(self, payment: Payment) -> str: ...
    def verify(self, payment: Payment, provider_reference: str) -> bool: ...


@transaction.atomic
def prepare_purchase(user, plan):
    get_user_model().objects.select_for_update().get(pk=user.pk)
    pending = Payment.objects.filter(
        user=user, status="PENDING", subscription__status="PENDING",
        subscription__plan=plan, amount=plan.price,
    ).first()
    if pending is None:
        subscription = Subscription.objects.create(user=user, plan=plan)
        pending = Payment.objects.create(
            user=user, subscription=subscription, amount=plan.price,
        )
    return {
        "status": "PENDING", "payment_id": pending.pk,
        "subscription_id": pending.subscription_id, "amount": str(pending.amount),
    }
