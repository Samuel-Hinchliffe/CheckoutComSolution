from typing import Protocol
from uuid import UUID

from payment_gateway_api.models import PaymentRequestResponse

# Storage Interface.
# This is so we can use the same interface for in-memory storage and eventually something persistent.


class StorageError(Exception):
    """A payment storage operation could not be completed."""


class PaymentStore(Protocol):
    def save(self, payment: PaymentRequestResponse) -> None:
        """Store a completed payment by its ID."""
        raise NotImplementedError("Please implement save")

    def get(self, payment_id: UUID) -> dict | None:
        """Return a payment document, or None if its ID is unknown."""
        raise NotImplementedError("Please implement get")
