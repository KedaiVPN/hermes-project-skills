# Provider adapter discovery and OTP state

Use this reference when a legacy provider client is obfuscated or when its OTP flow must move from a CLI into a tenant-aware web API.

## Discovery procedure

1. Load the legacy module only in a disposable process. Confirm exported functions and avoid executing an interactive login against a real account.
2. Inject a temporary Axios/fetch shim before loading the module. Return schema-shaped mock responses so execution advances from request OTP to verify and configuration fetch.
3. Capture only redacted facts: HTTP method, URL path, static header names/values, payload field names, response field paths, and retry/refresh behavior. Mask phone digits, OTPs, authorization values, cookies, challenge tokens, and IDs.
4. Compare the observed request and response shape with the provider adapter contract. Treat an obfuscated string or endpoint alone as a hypothesis until the runtime call confirms it.
5. Reimplement the adapter with explicit functions such as `requestOtp`, `verifyOtp`, `refreshSession`, and `getMerchantProfile`; make each function accept tenant-scoped state rather than reading the legacy session file.

## GoPay/GoBiz flow facts to verify

- The legacy flow requests OTP through the GoBiz login endpoint and sends a web-merchant header set alongside a JSON payload containing the normalized phone and country code.
- The request response contains an opaque OTP challenge value that is required by verification; this value is temporary provider state, not an application session.
- Verification submits the OTP and challenge value, then the successful response must be mapped to access/refresh/session credentials and merchant identity.
- Merchant profile/configuration may be a separate authenticated request; do not assume merchant ID is present in the token response.

## Current portal compatibility and browser errors

- Keep provider authentication endpoints separate from merchant data endpoints when the current portal does so: GoPay/GoBiz browser authentication may use `https://portal.gofoodmerchant.co.id/goid/...`, while merchant data can remain on `https://api.gobiz.co.id`.
- Treat the portal build header as rotating compatibility input. Use a configurable `GOPAY_APP_VERSION` (or equivalent) and update it from current portal evidence; an obsolete `x-appversion` can produce an upstream 401 that looks like a frontend `Failed to fetch`.
- Match the portal's phone normalization and device metadata, but never copy live credentials, OTPs, cookies, or tokens into fixtures, logs, or skill files.
- Diagnose in order: public health and CORS preflight, unauthenticated JSON response, deployment-host DNS/connectivity to the provider, sanitized upstream response, then service logs. This prevents changing frontend code when the provider is rejecting the server-side request.
- Return a stable, safe provider error to the browser; do not pass through arbitrary upstream response bodies, because they may expose account or challenge data.

## Adapter test matrix

- Request OTP: valid phone, malformed phone, provider 4xx/5xx, timeout, repeated request rate limit.
- Verify OTP: valid challenge, expired challenge, wrong OTP, replayed challenge, provider timeout, response missing required credentials.
- Isolation: two user IDs cannot read or overwrite each other's pending challenge or encrypted account session.
- Storage: database contains ciphertext only; logs contain no OTP, challenge, access token, refresh token, or authorization header.
- Lifecycle: connected, refresh success, refresh failure, logout/disconnect, and reconnect after expiry.

## Deployment and state-store boundary

- A process-local pending map is acceptable only for a single-process, restart-sensitive first implementation; use Redis or an encrypted expiring database row when systemd restarts, multiple workers, or horizontal scaling can occur, otherwise the browser can receive an OTP while the verifier has lost its challenge.
- Never persist the raw provider exception or response body as an account error. Map timeout, provider rejection, malformed response, and missing merchant identity to stable internal codes and generic messages.
- After deployment, verify the running commit, service state, local/public health, Nginx's actual document root, and the fetched bundle's API origin. Do not treat a successful build as proof that the browser serves that build.

A mock response test is required before deployment. A real test account is required before calling the adapter production-ready.
