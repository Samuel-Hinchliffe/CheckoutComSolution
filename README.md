# Instructions for candidates

This is the Python version of the Payment Gateway challenge. If you haven't already read the [README.md](https://github.com/cko-recruitment) in the root of this organisation, please do so now.

## Template structure
```
├── .editorconfig - don't change this. It ensures a consistent set of rules for submissions when reformatting code
├── .env.example
├── .python-version - Python version used by Pyenv (https://github.com/pyenv/pyenv).
├── Makefile - Makefile with commands such as install, run and test
├── docker-compose.yml - configures the bank simulator
├── pyproject.toml - project metadata, build system and dependencies
├── poetry.lock - Poetry lock file
├── main.py - app's entrypoint
├── payment_gateway_api/ - skeleton FastAPI API
├── imposters/ - contains the bank simulator configuration. Don't change this
└── tests/ - folder for tests
```

Feel free to change the structure of the solution, use a different test library etc.
## Run locally (PowerShell)

Install [Poetry](https://python-poetry.org/docs/#installation) if needed, then
open a new terminal so that the `poetry` command is available. This solution
requires Python 3.10 or later and has been checked with Python 3.10.

Create a .env file in the project root using .env.example, and set the bank endpoint:

    bank_endpoint=http://localhost:8080/payments

The app loads this file at startup. An existing bank_endpoint environment
variable takes priority over the .env value.

From this project directory:

```powershell
poetry env use 3.10
poetry install
poetry run python main.py
```

Open http://localhost:8000/ for the starter response or
http://localhost:8000/docs for Swagger UI. Stop the app with Ctrl+C.

Run tests in a second terminal:

```powershell
poetry run python -m pytest -vv
```

To start the supplied bank simulator, with Docker running:

```powershell
docker compose up -d
```

The simulator listens on http://localhost:8080. `POST /payments` calls the bank,
saves the masked Authorized or Declined result, and returns its payment ID and
details. `GET /payments/{payment_id}` returns the saved, masked details
without contacting the bank. Missing payments return 404; invalid UUIDv4 IDs return 422.
Historical payments remain retrievable after their card expiry date.

Invalid input returns 422 with `status: Rejected` before calling the bank. Bank
errors return 502, and bank timeouts return 504; neither stores a payment result.
Storage or unexpected internal failures return a safe 500 response. The app shares
one bank HTTP client and closes it through its lifespan handler.
Raw server access logging and slash redirects are disabled to keep card details
out of logs and redirect headers when a caller puts them in an ID URL.

## Bank client tests

The bank client tests run the real BankClient with HTTPX MockTransport, using the
JSON replies in tests/resources/ for authorized and declined outcomes. The payment
route tests assert the outgoing URL and payload, including leading-zero card numbers
and CVVs, and check the exact masked response for both decisions. These tests do not
need the simulator running. A fixture sets bank_endpoint to a controlled URL, so
they also run without a local .env file.

The bank client makes one request with a five-second timeout. Non-200 replies and
transport failures raise BankUnavailable. Timeouts raise BankTimeout because the outcome is
unknown. Neither failure automatically retries the payment.
