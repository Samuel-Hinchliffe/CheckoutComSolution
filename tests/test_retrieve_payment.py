"""Payment retrieval tests using stored data and the real HTTP route."""

from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from payment_gateway_api.app import app
from payment_gateway_api.interface.PaymentStore import StorageError
from payment_gateway_api.models import PaymentRequestResponse


def test_retrieve_historical_payment(
    payment_record: PaymentRequestResponse, bank_endpoint: str,
) -> None:
    """A stored payment remains retrievable after the card has expired."""

    payment_record.status = "Declined"
    payment_record.expiry_year = 1999

    with TestClient(app) as client:

        # Save and retrieve the fixture.
        app.state.database.save(payment_record)
        app.state.bank = None
        response = client.get(f"/payments/{payment_record.id}")

    assert response.status_code == 200
    assert response.json() == payment_record.model_dump(mode="json")


def test_retrieve_unknown_payment(bank_endpoint: str) -> None:
    """A valid UUID with no stored payment returns 404."""

    with TestClient(app) as client:
        app.state.bank = None
        response = client.get(f"/payments/{uuid4()}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Payment not found"}


@pytest.mark.parametrize("payment_id", [
    "not-a-uuid",
    "0123456789012347",
    "00000000-0000-1000-8000-000000000001",
])
def test_retrieve_invalid_payment_id(payment_id: str, bank_endpoint: str) -> None:
    """Invalid IDs are rejected before the route needs storage or the bank."""

    """UUID non 4 edge case?"""

    with TestClient(app) as client:
        app.state.database = None
        response = client.get(f"/payments/{payment_id}")

    assert response.status_code == 422
    assert response.json() == {
        "status": "Rejected", "detail": "Invalid payment request",
    }
