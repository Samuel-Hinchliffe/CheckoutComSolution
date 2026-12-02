"""Send payments to the acquiring bank and validate its replies."""
from pathlib import Path
from pydantic import HttpUrl
import httpx
from dotenv import load_dotenv
from payment_gateway_api.models import BankPaymentRequest, BankPaymentResponse


class BankUnavailable(Exception):
    """The bank did not return a usable payment decision."""


class BankTimeout(Exception):
    """The bank did not answer in time, so the payment outcome is unknown."""


class BankClient:
    """Send one payment request using the supplied HTTP client."""

    def __init__(
        self,
        client: httpx.Client,
        url: HttpUrl
    ) -> None:
        """Receive the HTTP client and load the bank endpoint from .env."""
        """We do this specifically to swap the client for testing. In live use real httpx client, in test mode, use the stubbed"""

        self.client = client
        self.url = url

    def process_payment(self, payment: BankPaymentRequest) -> BankPaymentResponse:
        """Send the payment once and return a validated bank decision."""

        try:

            # Use the injected client.
            response = self.client.post(
                self.url,
                json=payment.model_dump(),
                timeout=5.0,
            )

            # An HTTP error is an unknown outcome, not a declined payment.
            if response.status_code != 200:
                raise BankUnavailable("Bank outcome could not be confirmed")

            # If it does not fit our model, it will error here.
            return BankPaymentResponse.model_validate(response.json())

        except httpx.TimeoutException:
            # The bank may have processed the payment, so do not retry it.
            raise BankTimeout(
                "Bank response timed out; payment outcome unknown") from None
        except (httpx.RequestError, ValueError):
            # Bank bodies and validation errors can contain card details.
            raise BankUnavailable(
                "Bank outcome could not be confirmed") from None
