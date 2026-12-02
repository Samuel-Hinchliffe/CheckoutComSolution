"""Dictionary storage for completed payment records."""

from uuid import UUID
from payment_gateway_api.models import PaymentRequestResponse
from payment_gateway_api.interface.PaymentStore import PaymentStore


class InMemoryPaymentStore(PaymentStore):
    """Keep independent payment snapshots for this store's lifetime."""

    def __init__(self) -> None:
        """Create an empty document store."""

        # UUID -> payment document
        # this is our document.
        self._payments: dict[UUID, dict] = {}

    def save(self, payment: PaymentRequestResponse) -> None:
        snapshot = payment.model_dump()
        uuid = snapshot["id"]
        self._payments[uuid] = snapshot

    def get(self, payment_id: UUID) -> dict | None:
        record = self._payments.get(payment_id)
        return record.copy() if record is not None else None
