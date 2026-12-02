"""Sample payment data and endpoint settings shared by tests."""


import pytest
from uuid import uuid4

from payment_gateway_api.models import BankPaymentRequest, PaymentRequestResponse


@pytest.fixture
def bank_endpoint(monkeypatch: pytest.MonkeyPatch) -> str:
    """Set a fake endpoint"""
    """To over-ride the env bank endpoint"""

    endpoint = "https://fake.bank.api:8080/payments"
    monkeypatch.setenv("bank_endpoint", endpoint)
    return endpoint


@pytest.fixture
def bank_payment_request() -> BankPaymentRequest:
    """Return a fresh payment with leading zeros and a future expiry."""

    return BankPaymentRequest(
        card_number="0123456789012347",
        expiry_date="12/9999",
        currency="GBP",
        amount=1050,
        cvv="007",
    )


@pytest.fixture
def payment_request() -> dict:
    """Return valid merchant input with leading-zero card details."""
    return {
        "card_number": "0123456789012347",
        "expiry_month": 2,
        "expiry_year": 9999,
        "currency": "GBP",
        "amount": 1050,
        "cvv": "007",
    }


@pytest.fixture
def payment_record() -> PaymentRequestResponse:
    """Return a completed payment containing only safe card details."""
    return PaymentRequestResponse(
        id=uuid4(),
        status="Authorized",
        masked_card_number="************2347",
        expiry_month=12,
        expiry_year=2030,
        currency="GBP",
        amount=1050,
    )
