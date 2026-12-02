"""Tests for storing and retrieving completed payment records."""

from uuid import uuid4

import pytest

from payment_gateway_api.in_memory_payment_store import InMemoryPaymentStore
from payment_gateway_api.interface.PaymentStore import PaymentStore
from payment_gateway_api.models import PaymentRequestResponse, PaymentRequestStatus


@pytest.mark.parametrize("status", ["Authorized", "Declined"])
def test_save_and_get_payment(
    payment_record: PaymentRequestResponse, status: PaymentRequestStatus
) -> None:
    """Both completed bank decisions can be retrieved through the interface."""
    store: PaymentStore = InMemoryPaymentStore()
    payment_record.status = status

    store.save(payment_record)

    # Is the model same as in db/
    assert store.get(payment_record.id) == payment_record.model_dump()


def test_get_unknown_payment(payment_record: PaymentRequestResponse) -> None:
    """An unknown ID returns None even when another payment exists."""
    store = InMemoryPaymentStore()
    store.save(payment_record)
    assert store.get(uuid4()) is None


def test_save_takes_snapshot_of_input(
    payment_record: PaymentRequestResponse,
) -> None:
    """Changing the input model after saving leaves its stored document intact."""
    store = InMemoryPaymentStore()
    store.save(payment_record)

    # Fixture is 1050. If we edit it here  it does not edit what is in the db.
    # We want items copied by value not ref.
    payment_record.amount = 2000

    retrieved = store.get(payment_record.id)
    assert retrieved["amount"] == 1050


def test_get_returns_independent_snapshot(
    payment_record: PaymentRequestResponse,
) -> None:
    """Changing a retrieved document leaves the stored payment intact."""
    store = InMemoryPaymentStore()
    store.save(payment_record)

    retrieved = store.get(payment_record.id)
    assert retrieved is not None
    # A shared dictionary lets callers change storage even without a race condition.
    retrieved["amount"] = 2000

    assert store.get(payment_record.id) == payment_record.model_dump()
