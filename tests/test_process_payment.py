"""Payment route tests with a real store and simple stubbed bank replies."""

import json
from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient

from payment_gateway_api.app import app
from payment_gateway_api.bank import BankClient
from payment_gateway_api.models import PaymentRequestResponse


# Integration Tests
@pytest.mark.parametrize("authorized,last_digit", [(True, "7"), (False, "8")])
def test_process_payment_saves_bank_decision(
    payment_request: dict, bank_endpoint: str, authorized: bool, last_digit: str,
) -> None:
    """Authorized and declined payments are masked, saved and retrievable."""
    """Odd numbers are good, even creates failures. As expected."""

    payment_request["card_number"] = "012345678901234" + last_digit
    bank_requests = []

    # Stub the banks output.
    def stub_bank(request: httpx.Request) -> httpx.Response:
        bank_requests.append(request)
        return httpx.Response(200, json={
            "authorized": authorized,
            "authorization_code": "0bb07405-6d44-4b50-a14f-7ae0beff13ad" if authorized else "",
        })

    # Lets test it against the live routes.
    with TestClient(app) as client:
        with httpx.Client(transport=httpx.MockTransport(stub_bank)) as http_client:
            app.state.bank = BankClient(client=http_client, url=bank_endpoint)
            response = client.post("/payments", json=payment_request)

        # Will always be a valid response. Even if auth or denied.
        assert response.status_code == 200
        payment = response.json()
        payment_id = UUID(payment["id"])
        assert payment_id.version == 4
        assert payment == {
            "id": str(payment_id),
            "status": "Authorized" if authorized else "Declined",
            "masked_card_number": "************234" + last_digit,
            "expiry_month": payment_request["expiry_month"],
            "expiry_year": payment_request["expiry_year"],
            "currency": payment_request["currency"],
            "amount": payment_request["amount"],
        }
        assert len(bank_requests) == 1
        assert bank_requests[0].method == "POST"
        assert str(bank_requests[0].url) == bank_endpoint
        assert json.loads(bank_requests[0].content) == {
            "card_number": payment_request["card_number"],
            "expiry_date": "02/9999",
            "currency": payment_request["currency"],
            "amount": payment_request["amount"],
            "cvv": payment_request["cvv"],
        }

        # Now pull from db, is it what we put in?
        retrieved = client.get(f"/payments/{payment_id}")
        assert retrieved.status_code == 200
        assert retrieved.json() == payment


def test_process_payment_rejects_invalid_input(
    payment_request: dict, bank_endpoint: str,
) -> None:
    """Invalid input is rejected before the bank or storage is used."""

    payment_request["card_number"] += "x"
    payment_request["cvv"] = "12345"

    with TestClient(app) as client:
        app.state.bank = None
        response = client.post("/payments", json=payment_request)

        assert response.status_code == 422
        assert response.json() == {
            "status": "Rejected", "detail": "Invalid payment request",
        }
        assert app.state.database._payments == {}

    assert payment_request["card_number"] not in response.text
    assert payment_request["cvv"] not in response.text


def test_process_payment_rejects_unknown_fields(
    payment_request: dict, bank_endpoint: str,
) -> None:
    payment_request["unexpected"] = "invalid"
    with TestClient(app) as client:
        app.state.bank = None
        response = client.post("/payments", json=payment_request)
        assert response.status_code == 422
        assert response.json()["status"] == "Rejected"
        assert app.state.database._payments == {}


@pytest.mark.parametrize("body", [
    b"not JSON", b"[]", b'"0123456789012347"',
    b'{"authorized": "false", "authorization_code": ""}',
    b'{"authorized": true, "authorization_code": ""}',
])
def test_process_payment_malformed_bank_response_returns_502(
    payment_request: dict, bank_endpoint: str, body: bytes,
) -> None:
    calls = []

    def stub_bank(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, content=body)

    with TestClient(app) as client:
        with httpx.Client(transport=httpx.MockTransport(stub_bank)) as http_client:
            app.state.bank = BankClient(client=http_client, url=bank_endpoint)
            response = client.post("/payments", json=payment_request)
        assert response.status_code == 502
        assert response.json() == {"detail": "Bank outcome could not be confirmed"}
        assert app.state.database._payments == {}
    assert len(calls) == 1
    assert payment_request["card_number"] not in response.text
    assert payment_request["cvv"] not in response.text
