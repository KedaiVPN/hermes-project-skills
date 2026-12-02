# License API integration checks

When migrating shell-script license checks to an HTTP API:

1. Confirm the intended service-specific endpoint and inspect its server-side implementation or a safe response fixture. Do not infer response fields from the URL.
2. Parse JSON structurally (`jq -e`) rather than with `grep` when possible. Distinguish transport failure, non-2xx HTTP status, invalid JSON, and a valid response with `valid: false`.
3. Confirm which fields are required and what each means. If the contract includes a service discriminator, require the expected value (such as `tunneling`) as well as `valid: true`; do not require a field unless the endpoint returns it.
4. Validate date values before storing or using them for expiry calculations. Fail closed on missing or malformed license data, but keep the failure non-destructive and explain the reason.
5. Store only license metadata in dedicated paths. Do not conflate it with customer accounts, credentials, or tunneling configuration.
6. Exercise fixtures for success, wrong tag, invalid/expired license, missing fields, malformed JSON, and unavailable endpoint before deployment.

A route such as `/api/check/tunneling` suggests a service scope but does not, by itself, establish that the response JSON includes `"tag": "tunneling"`. Verify the endpoint contract first.
