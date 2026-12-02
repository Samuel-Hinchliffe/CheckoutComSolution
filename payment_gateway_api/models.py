"""Pydantic contracts for merchant payments and the bank simulator."""

from datetime import datetime, timezone
from typing import Literal, Annotated
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr, UUID4, model_validator


# Between 14-19 characters long
# Must only contain numeric characters
# Keep these as strings, can start with zeros.
# This regex checks if one digit exists. (Must contain only numbers)
# We use StrictStr over Str here so we enforce that the input is already a string.
CardNumber = Annotated[
    StrictStr,
    Field(min_length=14,
          max_length=19,
          pattern=r"^[0-9]+\z",
          description="Between 14-19 characters long. Must only contain numeric characters"),
]
# Typically a CVV is 3 numbers.
# But AMEX is 4.
CVV = Annotated[
    StrictStr,
    Field(min_length=3,
          max_length=4,
          pattern=r"^[0-9]+\z",
          description="Must be 3-4 characters long. Must only contain numeric characters"),
]

# "Payment gateways cannot return a full card number as this is a serious compliance risk. However, it is fine to return the last four digits of a card"
MaskedCardNumber = Annotated[
    StrictStr,
    Field(
        min_length=14,
        max_length=19,
        pattern=r"^\*{10,15}[0-9]{4}\z",
        description="All characters masked with stars except the last four digits",
    ),
]
# Card expiry constraints.
# Should it be 1946 for year min?
ExpiryMonth = Annotated[int, Field(
    strict=True, ge=1, le=12, description="Value must be between 1-12")]
ExpiryYear = Annotated[int, Field(
    strict=True, ge=1, le=9999, description="Value must be in the future")]

# Expire Date
# MM/YYYY validation.
ExpireDate = Annotated[
    StrictStr,
    Field(
        pattern=r"^(0[1-9]|1[0-2])/[0-9]{4}\z",
        description="Expiry date in MM/YYYY format",
    ),
]

# We're dealing with
Amount = Annotated[
    StrictInt,
    Field(
        gt=0,
        le=9999999999,  # I took this from here: https://api-reference.checkout.com/tag/payments/POST/payments
        description="Payment amount in minor currency units, e.g. pence",
    ),
]

# "Ensure your submission validates against no more than 3 currency codes"
Currency = Literal["GBP", "USD", "EUR"]

# Must be one of the following values Authorized, Declined
PaymentRequestStatus = Literal["Authorized", "Declined"]


class AppModel(BaseModel):
    """
    # We want all of our models here by default
    # to use this extra strict config.
    """
    model_config = ConfigDict(validate_assignment=True, extra="forbid")


class PaymentDetails(AppModel):
    """
    I've created PaymentDetails to stay DRY. 
    Otherwise we will be passing these 4 fields everywhere.

    `amount`:
    Represents the amount in the minor currency unit. For example, if the currency was USD then
        - $0.01 would be supplied as 1
        - $10.50 would be supplied as 1050

    """
    expiry_month: ExpiryMonth
    expiry_year: ExpiryYear
    currency: Currency
    amount: Amount


class PaymentRequest(PaymentDetails):
    """Merchant input for processing a payment."""
    """We will use this on the 'Processing a payment' """

    card_number: CardNumber
    cvv: CVV

    @model_validator(mode="after")
    def validate_future_expiry(self) -> "PaymentRequest":
        "Ensure the combination of expiry month + year is in the future"
        "We do this here, and not in payment details because the future rule applies specifically here, but perhaps not elsewhere. "

        now = datetime.now(timezone.utc)
        if (self.expiry_year, self.expiry_month) <= (now.year, now.month):
            raise ValueError(
                "Ensure the combination of expiry month + year is in the future")

        return self


class PaymentRequestResponse(PaymentDetails):
    """Safe details returned after an authorized or declined payment."""
    """ We will see this as a response on the 'Retrieving a payment’s details' route """

    id: UUID4
    status: PaymentRequestStatus
    masked_card_number: MaskedCardNumber


class RetrievePaymentRequest(AppModel):
    """Identifier supplied when retrieving a payment."""
    """Will be used when the client asks for payment details. See 'Retrieving a payment’s details'  """

    id: UUID4


# Both merchant operations return the same safe payment details.
# for the output of both routes.
RetrievePaymentResponse = PaymentRequestResponse


class PaymentErrorResponse(AppModel):
    """Safe error message returned by the payment API."""

    detail: StrictStr


class RejectedPaymentResponse(AppModel):
    """Safe response for invalid merchant input."""

    status: Literal["Rejected"]
    detail: StrictStr


class InternalErrorResponse(AppModel):
    """Safe unexpected-error response with a generated request ID."""

    detail: StrictStr
    request_id: UUID4


class BankPaymentRequest(AppModel):
    """Payload sent to POST /payments on the supplied bank simulator."""
    """Internal call."""

    card_number: CardNumber
    expiry_date: ExpireDate
    currency: Currency
    amount: Amount
    cvv: CVV

    @model_validator(mode="after")
    def validate_future_expiry(self) -> "BankPaymentRequest":
        """Ensure the bank request has a future expiry month and year."""

        # Check again here in case this model is created directly.
        month, year = self.expiry_date.split("/")
        now = datetime.now(timezone.utc)
        if (int(year), int(month)) <= (now.year, now.month):
            raise ValueError(
                "Ensure the combination of expiry month + year is in the future")

        return self


class BankPaymentResponse(AppModel):
    """Successful bank HTTP response, including a declined payment."""
    """Internal call."""
    """
    If any of the required fields is missing from the request the simulator returns a 400 Bad Request status code with an error message.
    If all fields are present, then the response will be dependent on the provided card number:
        If the card number ends on an odd number (1, 3, 5, 7, 9) then the simulator returns an 200 Ok authorized response with a new random authorization_code
        If the card number ends on an even number (2, 4, 6, 8) then the simulator returns an 200 Ok unauthorized response
        If the card number ends on a zero (0) then the simulator returns an error in the form of a 503 Service Unavailable response
    """

    """
    Good Response
    {
    "authorized": true,
    "authorization_code": "0bb07405-6d44-4b50-a14f-7ae0beff13ad"
    }"""

    """
    Bad Response
    {
    "authorized": false,
    "authorization_code": ""
    }
    """

    # Coercing strings or numbers here could misclassify an unknown bank outcome.
    authorized: StrictBool  # Bank can respond true or false.
    authorization_code: UUID | Literal[""]  # Valid uuid or empty string.

    @model_validator(mode="after")
    def validate_authorization_code(self) -> "BankPaymentResponse":

        # Does UUID exist and is it a valid uuid?
        has_code = isinstance(self.authorization_code, UUID)

        # We know that if authorised it must have a code.
        # We know that if auth is false, we should a empty string.
        if self.authorized == has_code:
            return self

        # The bank has responded wrong.
        raise ValueError(
            "Authorized payments require a UUID; "
            "declined payments require an empty code"
        )
