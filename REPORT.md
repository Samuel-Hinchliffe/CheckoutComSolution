# Method & Summary

This was a fantastic project. I really enjoyed working on it.

I built the payment gateway with the supplied FastAPI template. I kept the structure and solution small and simple. So it's easy to explain and read. Pydantic models are the core of this solution, everything is strictly set and defined from the models.

Merchant input is validated before contacting the bank automatically as well as the outputs as well. This makes for clearer documentation in OpenAPI as well making it easier to find issues / as well as preventing them.

I've used dependency injection in a few areas here. Mainly the interface for interacting with the database. In our case it was a interface that enforced usage of getting details and setting details. I've done this mainly, so we can replace the in memory database with a more durable ACID compliant database, such as Postgres. This would allow for minimal impact on the application code.

Failures are clearly defined and captured. Firstly to prevent the leakage of sensitive card data as well as for documenation purposes.

The in memory solution isn't perfect. It doesn't feature a lock and therefore is subjective to your typical race condition, select and update for example. This is although by design, I wanted to keep this logic simple and easily explained. It also doesn't feature persistence.

# Future Work

- I would like to see a more realistic entrypoint to the API from the merchants perspective. I tried to design a idempotency key system, but without having a fixed reference point such as a checkout-id it almost felt redundant as the key would just re-gen per call without a fixed reference for the key to be against.

- I would expand the tests to feature full end to end testing, as well as race conditions and unexpected error with retries.

- Migrate away from a temporary in-memory non persistent dictionary to an ACID compliant database, my initial instincts suggest Postgres.

- I would also make this system event driven with Kafka & Rabbit. I would suggest this because payment events cannot be lost. Kafka allows us to replay events, and relying on webhooks from the bank alone might not be sufficient. I would suggest an outbox model here as well. We cannot sacrifice system consistency for availably here. As incorrect data being returned to the user or even worse the database would be a failure here.

- Add more logging. So we have more observability.
