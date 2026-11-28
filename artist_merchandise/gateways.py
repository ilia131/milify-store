from typing import Protocol

from live_events.payments import PaymentProvider


class InstallmentProvider(PaymentProvider, Protocol):
    """Installment adapters also verify through the common payment contract."""


# External adapters require a separately reviewed integration and credentials.
ADAPTERS: dict[str, PaymentProvider] = {}
