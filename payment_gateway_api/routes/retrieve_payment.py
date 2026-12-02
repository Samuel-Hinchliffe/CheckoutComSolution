"""Payment retrieval route."""

# Use the payment's identifier to retrieve a previously processed payment. (this id is our own generate uuid from process payments)
# Return its ID, Authorized/Declined status, masked card number or last four
# digits, expiry month/year, currency and amount.
# The complete card number must stay out of the response.
# An in-memory store is sufficient; a real database is optional.

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Request
from pydantic import UUID4

from payment_gateway_api.models import (PaymentErrorResponse, RejectedPaymentResponse,
                                        RetrievePaymentResponse,
                                        )
from payment_gateway_api.interface.PaymentStore import PaymentStore


router = APIRouter()


@router.get(
    "/payments/{payment_id}",
    responses={
        404: {"model": PaymentErrorResponse, "description": "Payment not found"},
        422: {"model": RejectedPaymentResponse, "description": "Rejected invalid payment ID. Must be UUID4."},
    },
)
def payment_details(
    payment_id: Annotated[UUID4, Path()], request: Request
) -> RetrievePaymentResponse:
    """Return the saved payment without contacting the bank."""

    database: PaymentStore = request.app.state.database
    payment = database.get(payment_id)

    # Return 404 if not found.
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found")

    return RetrievePaymentResponse(**payment)
