from typing import Protocol


class OTPProvider(Protocol):
    def send(self, *, number: str, code: str) -> None:
        """Return after provider acceptance, or raise on delivery failure."""


def get_approved_provider() -> OTPProvider | None:
    # A reviewed integration must explicitly implement this factory.
    return None
