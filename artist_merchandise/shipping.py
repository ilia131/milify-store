from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class CarrierEvent:
    tracking: str
    state: str
    occurred_at: datetime


class CarrierAdapter(Protocol):
    def latest_event(self, tracking: str) -> CarrierEvent: ...
