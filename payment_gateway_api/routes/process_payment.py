"""Payment processing route."""

# Required input:
# - Card number: numeric text containing 14 to 19 digits.
# - Expiry month: an integer from 1 to 12.
# - Expiry year: together with the month, identifies a future month.
# - Currency: a three-letter ISO code; support at most three currencies.
# - Amount: an integer expressed in the currency's minor unit.
# - CVV: numeric text containing three or four digits.
#
# Invalid input produces Rejected without contacting the bank.
# Valid input goes to the bank for an Authorized or Declined decision.
# The result includes a payment ID, status, last four card digits,
# expiry month/year, currency and amount. Never return the complete card number.

from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request

from payment_gateway_api.bank import BankClient, BankTimeout, BankUnavailable
from payment_gateway_api.interface.PaymentStore import PaymentStore
from payment_gateway_api.models import BankPaymentRequest, PaymentRequest, PaymentRequestResponse, BankPaymentResponse, CardNumber, MaskedCardNumber

router = APIRouter()


def mask_card_number(number: CardNumber) -> MaskedCardNumber:

    # Get the last 4 of the card number.
    last_four = number[-4:]
    masked_prefix = "*" * (len(number) - 4)

    return masked_prefix + last_four


@router.post(
    "/payments",

    # For swagger.
    responses={
        # Model validation error.
        422: {"description": "Rejected invalid payment request"},
        
        # Unexpected
        500: {"description": "Unexpected Error"},

        # Bank Error.
        502: {"description": "Bank outcome could not be confirmed"},

        # Bank Timeout.
        504: {"description": "Bank response timed out"},
    },
)
def process_payment(payment: PaymentRequest, request: Request) -> PaymentRequestResponse:
    """Ask the bank for a decision, save the masked payment and return it."""

    # Bring in db and bank from global state.
    database: PaymentStore = request.app.state.database
    bank: BankClient = request.app.state.bank

    # Could put this in a shared utils file.
    # I think this is the only place that uses this?
    expiry_date = f"{payment.expiry_month:02d}/{payment.expiry_year:04d}"

    # Create a request to send to the bank.
    bank_request = BankPaymentRequest(
        card_number=payment.card_number,
        expiry_date=expiry_date,
        currency=payment.currency,
        amount=payment.amount,
        cvv=payment.cvv,
    )

    # Ask the bank to process this payment.
    # Any known errors we will catch it here.
    try:

        # What did the bank say?
        bank_response: BankPaymentResponse = bank.process_payment(
            payment=bank_request)
    except BankTimeout as error:
        # Bank timeout?
        raise HTTPException(status_code=504, detail=str(error)) from None
    except BankUnavailable as error:
        # Bank had a request error. The outcome cannot be confirmed.
        raise HTTPException(status_code=502, detail=str(error)) from None

    card_status = "Authorized" if bank_response.authorized else "Declined"
    masked_card_number = mask_card_number(payment.card_number)

    # We will use UUID4 here.
    # This is what we want to return to the user.
    result = PaymentRequestResponse(
        id=uuid4(),  # Create our own id!
        status=card_status,
        masked_card_number=masked_card_number,
        expiry_month=payment.expiry_month,
        expiry_year=payment.expiry_year,
        currency=payment.currency,
        amount=payment.amount,
    )

    # I've abstracted away the actual saving mechanism here.
    # So in the future, when `database` is changed, the application code
    # can remain mostly unchanged.
    database.save(result)
    return result
