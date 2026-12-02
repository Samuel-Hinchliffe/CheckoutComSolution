from contextlib import asynccontextmanager
import logging
import os
from pathlib import Path
from typing import Dict
from uuid import uuid4

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

from payment_gateway_api.bank import BankClient
from payment_gateway_api.routes import process_payment, retrieve_payment
from payment_gateway_api.in_memory_payment_store import InMemoryPaymentStore

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create one bank HTTP client and close it when the app shuts down."""
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")

    # DB. In memory for now.
    # Please see the interface that implements the store/db.
    app.state.database = InMemoryPaymentStore()

    with httpx.Client() as http_client:

        # Dependency injection on the bank client.
        # This is so we can use it for Tests.
        # I've done this in the global state, so per instance we don't need to constantly inject live values.
        app.state.bank = BankClient(
            client=http_client,
            url=os.getenv("bank_endpoint"),
        )
        yield


app = FastAPI(lifespan=lifespan, redirect_slashes=False)
app.include_router(process_payment.router)
app.include_router(retrieve_payment.router)


# We do not want to reveal any sensitive data on unexpected errors.
# Like card details.
@app.middleware("http")
async def handle_unexpected_error(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    """Return a safe 500 for unexpected request errors."""

    try:
        return await call_next(request)
    except Exception as error:

        # Should use logger here.
        request_id = str(uuid4())
        # print("Unexpected error request_id=%s type=%s",
        #       request_id, type(error).__name__)

        # Inside the except block
        logger.error(
            "Unexpected error request_id=%s type=%s",
            request_id,
            type(error).__name__,
        )

        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error",
                     "request_id": request_id},
        )


# This will handle any request validation exceptions.
# So when live, we don't return card data in the validation error.
@app.exception_handler(RequestValidationError)
async def reject_invalid_request(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    """Reject invalid requests without reflecting card details"""

    return JSONResponse(
        status_code=422,
        content={"status": "Rejected", "detail": "Invalid payment request"},
    )


@app.get("/")
async def ping() -> Dict[str, str]:
    return {"app": "payment-gateway-api"}
