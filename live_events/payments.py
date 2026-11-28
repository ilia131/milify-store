from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework.exceptions import ValidationError

from subscriptions.models import Payment

from .services import audit, ensure_payable, locked_order


@dataclass(frozen=True)
class PaymentRequest:
    merchant_reference: str
    amount_toman: Decimal
    callback_url: str


@dataclass(frozen=True)
class PaymentVerification:
    merchant_reference: str
    provider_reference: str
    amount_toman: Decimal


class PaymentProvider(Protocol):
    def create_checkout(self, payment: PaymentRequest) -> str: ...
    def verify(self, authority: str) -> PaymentVerification: ...


@transaction.atomic
def prepare_top_up(user, amount, key):
    get_user_model().objects.select_for_update().get(pk=user.pk)
    payment, created = Payment.objects.get_or_create(user=user, purpose="WALLET_TOP_UP", request_key=key,
                                                     defaults={"amount": amount})
    if payment.amount != amount:
        raise ValidationError("Payment key already used with a different amount.")
    if created:
        audit(user, "prepare_top_up", payment)
    return payment


@transaction.atomic
def prepare_ticket_payment(user, pk):
    order = locked_order(pk, user)
    ensure_payable(order)
    if order.payment_id:
        return order.payment
    payment = Payment.objects.create(user=user, purpose="TICKET_BANK", amount=order.total)
    order.payment = payment
    order.save(update_fields=["payment"])
    audit(user, "prepare_bank_ticket", order)
    return payment
