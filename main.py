import uvicorn

# Design considerations.
# 1. Keeping it simple. This is a demo, not a live app. So we keep it lean.
# 2. Tests and Pydantic models come first. We know how our data is shaped and what routes must return.
# 3. Card Number is a string. Some card numbers start with zeros.
# 4. The spec only allows for 3 currency values. I've chosen the 3 most common.GBP, USB and EUR
# 5. The pydantic models must be strict. We know the schema, and therefore shouldn't accept rouge values.
# 6. I am keeping all the models under 1 file. We can split each model into their own file under models/ but we will keep it simple for now.
# 7. DB will be all in memory, as mentioned in the guide. For simplicity.
# 8. I've used dependency injection for some classes. The Bank's http client is injected so we can swap in a stubbed client.
# 9. I set a 5 second timeout on the bank. We need a cap.
# 10. The in memory db will only need to store the successful payments. As route 2 only responds with that. We will omit intention from the design.

# Assumptions
# 1. The network is stable and doesn't require backoff mechanisms for the bank simulator.
# 2. Idempotency is for a demo is likely overkill.
# 3. The maximum valid year for a cards expire month is 9999
# 4. We accept American Express. Therefore a CVV can be 3 or 4 values.
# 5. We're working in a small dataset and therefore UUID4 is acceptable.
# 6. Valid expire and date must be in format MM/YYYY
# 7. Not tested yet, but I assume a bad response from the bank will have a null auth code.
# 8. An int for the `amount` is reasonable for a demo as we're dealing with minor units with 9999999999 being the max number.
# 9. The params sent to the bank simulator must follow the same schema as we accepted on the route.
# 10. "If the card number ends on an even number (2, 4, 6, 8) then the simulator returns an 200 Ok unauthorized response" is not a typo.
# 11. I've set a 5 second timeout on the bank. I assume that a request beyond 5 seconds is too long.
# 12. Similar to the storage requirement, we don't want any card data exposed on errors.
# 13. For the sake of simplicity, I've not factored in a merchant id system.


def main():
    uvicorn.run(
        app="payment_gateway_api.app:app",
        host='0.0.0.0',
        port=8000,
        reload=True,
        workers=1,
        access_log=False,
    )


if __name__ == "__main__":
    main()
