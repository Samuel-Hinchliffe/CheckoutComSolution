"""Bank model tests and HTTP client tests with stubbed bank replies."""

from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID
import httpx
import pytest
from pydantic import ValidationError
from payment_gateway_api.bank import BankClient, BankTimeout, BankUnavailable
from payment_gateway_api.models import BankPaymentRequest


def test_valid_bank_payment_request() -> None:
    """Keep the card number and CVV as strings, including leading zeros."""

    # Edge case, CVV of 007 should remain 007. It's why I chose a string instead of an int.
    valid_bank_payment_request = BankPaymentRequest(
        card_number="0123456789012347",
        expiry_date="02/2030",
        currency="GBP",
        amount=1050,
        cvv="007",
    )

    # If the card number ends on an even number (2, 4, 6, 8) then the simulator returns an 200 Ok unauthorized response
    assert valid_bank_payment_request.card_number == "0123456789012347"
    assert valid_bank_payment_request.cvv == "007"
    assert valid_bank_payment_request.expiry_date == "02/2030"
    assert valid_bank_payment_request.amount == 1050


def test_valid_bank_payment_request_min_edges() -> None:
    """Accept the smallest amount and an all-zero CVV."""

    # Test it with min edge cases.
    valid_bank_payment_request_edges = BankPaymentRequest(
        card_number="0000000000000000001",
        expiry_date="12/9999",
        currency="GBP",
        amount=1,
        cvv="000",
    )

    assert valid_bank_payment_request_edges.card_number == "0000000000000000001"
    assert valid_bank_payment_request_edges.expiry_date == "12/9999"
    assert valid_bank_payment_request_edges.currency == "GBP"
    assert valid_bank_payment_request_edges.amount == 1
    assert valid_bank_payment_request_edges.cvv == "000"


def test_valid_bank_payment_request_max_edges() -> None:
    """Accept the maximum card length, amount and CVV length."""

    # max edge cases
    valid_bank_payment_request_edges_max = BankPaymentRequest(
        card_number="9" * 19,  # 9999999999999999
        expiry_date="12/9999",
        currency="GBP",
        amount=9_999_999_999,
        cvv="9999",
    )

    assert valid_bank_payment_request_edges_max.card_number == "9" * 19
    assert valid_bank_payment_request_edges_max.expiry_date == "12/9999"
    assert valid_bank_payment_request_edges_max.currency == "GBP"
    assert valid_bank_payment_request_edges_max.amount == 9_999_999_999
    assert type(valid_bank_payment_request_edges_max.amount) is int
    assert valid_bank_payment_request_edges_max.cvv == "9999"


@pytest.mark.parametrize("field,value", [
    ("expiry_date", "13/2030"),
    ("expiry_date", "12/1999"),
    ("expiry_date", datetime.now(timezone.utc).strftime("%m/%Y")),

    ("amount", "1050"),
    ("amount", -1),
    ("amount", True),

    ("card_number", "0" * 13),
    ("card_number", "0" * 20),
    ("card_number", "0123456789012347\n"),
    ("card_number", "١" * 14),
    ("card_number", None),
    ("card_number", "0123456789012a"),
    ("card_number", 12345678901234),

    ("cvv", "12"),
    ("cvv", "12345"),
    ("cvv", "000\n"),
    ("cvv", "٠٠٠"),
    ("cvv", None),
    ("cvv", "00a"),
    ("cvv", 123),
    ("cvv", 12345),
    ("cvv", -123),

    ("expiry_date", "00/2030"),
    ("expiry_date", "1/2030"),
    ("expiry_date", "01/10000"),
    ("expiry_date", "12/9999\n"),
    ("expiry_date", None),

    ("currency", "gbp"),
    ("currency", "GBP "),
    ("currency", None),
    ("currency", "CAD"),

    ("amount", 0),
    ("amount", 10_000_000_000),
    ("amount", 1050.0),
    ("amount", 1.5),
    ("amount", False),
    ("amount", None),
])
def test_bank_payment_request_rejects_invalid_details(field: str, value: object) -> None:
    """The bank request must match the fields expected by the simulator."""
    """This test is for bad inputs"""

    # Swap item per run.
    request = {
        "card_number": "0123456789012347",
        "expiry_date": "02/2030",
        "currency": "GBP",
        "amount": 1050,
        "cvv": "007",
    }
    request[field] = value

    # We expect an error to be raised here.
    with pytest.raises(ValidationError):
        BankPaymentRequest(**request)


def test_bank_authorized_response(
    bank_payment_request: BankPaymentRequest, bank_endpoint: str
) -> None:
    """An odd-ending card receives an authorized decision and the bank's UUID."""

    response_body = (Path(__file__).parent / "resources" /
                     "bank_authorized.json").read_bytes()

    def stub_bank(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, content=response_body, headers={"Content-Type": "application/json"})

    with httpx.Client(transport=httpx.MockTransport(stub_bank)) as http_client:
        bank = BankClient(client=http_client, url=bank_endpoint)
        response = bank.process_payment(bank_payment_request)

    assert response.authorized is True
    assert response.authorization_code == UUID(
        "0bb07405-6d44-4b50-a14f-7ae0beff13ad")


def test_bank_declined_response(
    bank_payment_request: BankPaymentRequest, bank_endpoint: str
) -> None:
    """An even-ending card receives a declined decision with no authorization code."""

    bank_payment_request.card_number = "0123456789012348"
    response_body = (Path(__file__).parent / "resources" /
                     "bank_declined.json").read_bytes()

    def stub_bank(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, content=response_body, headers={"Content-Type": "application/json"})

    with httpx.Client(transport=httpx.MockTransport(stub_bank)) as http_client:
        bank = BankClient(client=http_client, url=bank_endpoint)
        response = bank.process_payment(bank_payment_request)

    assert response.authorized is False
    assert response.authorization_code == ""


@pytest.mark.parametrize("missing_field", [
    "card_number", "expiry_date", "currency", "amount", "cvv",
])
def test_bank_payment_request_rejects_missing_fields(
    bank_payment_request: BankPaymentRequest, missing_field: str
) -> None:
    """Incomplete payment data is rejected before it can be sent to the bank."""

    request = bank_payment_request.model_dump()
    del request[missing_field]

    with pytest.raises(ValidationError, match=missing_field):
        BankPaymentRequest(**request)


def test_bank_bad_request_response(
    bank_payment_request: BankPaymentRequest, bank_endpoint: str
) -> None:
    """The simulator's missing-fields 400 response is a bank error, not a decline."""

    def stub_bank(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={
            "error_message": "Not all required properties were sent in the request",
        })

    with httpx.Client(transport=httpx.MockTransport(stub_bank)) as http_client:
        bank = BankClient(client=http_client, url=bank_endpoint)
        with pytest.raises(BankUnavailable, match="^Bank outcome could not be confirmed$"):
            bank.process_payment(bank_payment_request)


def test_bank_zero_ending_card_response(
    bank_payment_request: BankPaymentRequest, bank_endpoint: str
) -> None:
    """A zero-ending card receives a 503, which must not become a decline."""

    bank_payment_request.card_number = "0123456789012340"

    def stub_bank(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={})

    with httpx.Client(transport=httpx.MockTransport(stub_bank)) as http_client:
        bank = BankClient(client=http_client, url=bank_endpoint)
        with pytest.raises(BankUnavailable, match="^Bank outcome could not be confirmed$"):
            bank.process_payment(bank_payment_request)


def test_bank_timeout(
    bank_payment_request: BankPaymentRequest, bank_endpoint: str
) -> None:
    """A bank read timeout raises BankTimeout."""

    def stub_bank(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Bank did not respond", request=request)

    with httpx.Client(transport=httpx.MockTransport(stub_bank)) as http_client:
        bank = BankClient(client=http_client, url=bank_endpoint)
        with pytest.raises(BankTimeout):
            bank.process_payment(bank_payment_request)


def test_bank_request_rejects_extra_fields(
    bank_payment_request: BankPaymentRequest,
) -> None:
    with pytest.raises(ValidationError):
        BankPaymentRequest(**bank_payment_request.model_dump(), unexpected="invalid")


def test_bank_request_validates_assignment(
    bank_payment_request: BankPaymentRequest,
) -> None:
    with pytest.raises(ValidationError):
        bank_payment_request.amount = "invalid"


@pytest.mark.parametrize("body", [
    b"not JSON", b"[]", b"null", b'"0123456789012347"', b"{}",
    b'{"authorized": "false", "authorization_code": ""}',
    b'{"authorized": true, "authorization_code": ""}',
    b'{"authorized": false, "authorization_code": "0bb07405-6d44-4b50-a14f-7ae0beff13ad"}',
    b'{"authorized": false, "authorization_code": "", "unexpected": "invalid"}',
])
def test_bank_malformed_response_is_unavailable(
    bank_payment_request: BankPaymentRequest, bank_endpoint: str, body: bytes,
) -> None:
    def stub_bank(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=body)

    with httpx.Client(transport=httpx.MockTransport(stub_bank)) as http_client:
        bank = BankClient(client=http_client, url=bank_endpoint)
        with pytest.raises(BankUnavailable, match="^Bank outcome could not be confirmed$"):
            bank.process_payment(bank_payment_request)
