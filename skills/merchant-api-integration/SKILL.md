---
name: merchant-api-integration
description: "Use for merchant API integration. Verify, isolate, deploy."
version: 1.0.0
metadata:
  hermes:
    tags: [merchant-api, payment-integration, otp-auth, reverse-engineering, multi-tenant, security]
---

# Merchant API Integration

## Operating rules

- Treat merchant/payment APIs as sensitive integrations: never log or request OTPs, passwords, access tokens, refresh tokens, API keys, or session files in chat.
- Use the provider's official app or portal only for user interaction. Reconstruct request shapes from owned artifacts or public documentation; do not bypass CAPTCHA, biometrics, certificate pinning, device binding, anti-tampering, or account controls.
- Keep provider credentials and sessions tenant-scoped. Every database read/write must include the authenticated `user_id`; never reuse a global file session in a multi-user web service.
- Do not claim an adapter is active until code is committed, deployed, the service restart is verified, a health check passes, and the exact adapter seam has a deterministic test.
- Match Izal's preferred delivery: implement directly, report concrete verification output, use Indonesian, and avoid emoji unless explicitly requested.

## Workflow

1. **Map the existing system.** Read the README together with the API routes, UI flow, database schema, crypto helpers, old CLI/session code, package manifests, and deployment unit. Trace who schedules polling, whether each check calls the provider, and where matching/state live; distinguish local QR generation from remote payment verification. Identify which code is obfuscated or global-state based before reusing it. Do not propose manual invoice creation in the provider app as a solution to an automated gateway when the gateway has no verified invoice-creation integration.
2. **Build a tight probe first.** Probe the provider endpoint from the same VPS/network as production with a sanitized payload and record only HTTP status, success flag, response shape, and non-sensitive error code. Separately probe health, CORS preflight, and the unauthenticated protected route.
3. **Separate endpoint host from client fingerprint.** Test candidate hosts and paths independently. A provider may expose authentication on one host and merchant data on another; a current app build header does not make an unsupported route valid. Treat `404 no route`, `401 client update`, timeout, and malformed response as different hypotheses.
4. **Implement provider adapter.** Keep OTP request and verification in dedicated module. Normalize phone numbers, use explicit timeouts, enforce challenge expiry, and return minimal non-secret result. When provider owns OTP format validation, accept only text field and forward it unchanged; do not trim, coerce, or impose digit/length rules. Forward user-selected delivery channels (e.g., SMS vs. WhatsApp) explicitly to provider payloads rather than hardcoding defaults.
5. **Preserve full anti-fraud and telemetry blobs.** When porting device-risk or anti-fraud telemetry payloads (e.g. `DeviceRiskBlob`, hardware fingerprints), ensure full untruncated blobs are preserved byte-for-byte; partial or truncated telemetry often causes upstream providers to return HTTP 200 success while silently suppressing OTP delivery. Check upstream response structures for delivery confirmation seeds or tracking tokens to distinguish genuine delivery from silent fraud suppression.
6. **Honor provider-specific cookie and host isolation.** In multi-host provider flows (e.g., account auth host vs. partner API host), inspect whether partner API endpoints authenticate exclusively via headers (such as `X-Merchant-*`) rather than cookies. Passing browser/account session cookies to header-only partner API hosts can contradict fresh authorization tokens and cause downstream endpoints (e.g., merchant detect or user info) to reject the request. Handle cookie name casing insensitively and provide fallback client identifiers (like UUID v4) when tracking cookies are omitted by upstream servers.
7. **Protect transient and durable state.** Keep OTP challenge material in short-lived server memory or encrypted tenant-scoped store. Encrypt durable access/refresh session data at rest. Never send tokens browser and never include them in audit metadata. When disconnecting or logging out merchant provider, purge both encrypted session tokens, in-memory pending OTP challenges, and any dependent merchant configs (such saved static QRIS payloads) atomically so system does not retain orphan credentials or show active config on disconnected account.
7. **Wire routes defensively.** Validate JSON Zod or an equivalent schema, apply authenticated ownership checks, use strict rate limits OTP request/verify, return JSON errors on upstream failures, and avoid exposing raw upstream bodies users. Provide explicit OTP reset/resend routes (`/connect/reset`) so users are not deadlocked in OTP verification screen if SMS fails to arrive. Automatically heal or expire database `otp_pending` state back to `disconnected` if in-memory challenge has expired or cleared across service restarts.
8. **Wire and verify UI only after API contract stable.** Use two-step phone → OTP form. provider-owned OTP validation, disable verify while submission is in flight, not based on guessed digit or length rules. If browser says `Failed fetch`, verify API URL, CORS/preflight, TLS, service health, and browser asset freshness before changing provider code. For stale payment UI, first compare exact authenticated status endpoint response persisted row, then trace response → polling promise/error → React state → conditional render. Keep status GETs database reads (apart from local expiry handling); never synchronously fetch merchant feed on each browser poll, because provider latency/outage must not prevent client from reading status already persisted as `paid`. Keep provider reconciliation in its independently scheduled/backend-controlled poller. Add regression test proves pending and paid status reads do not call provider and ownership remains user-scoped. Make paid branch visibly distinct and omit QR/payload there. Expose repeat polling failures plain user-facing wording means “status check failed; retrying,” not “payment failed”; do not claim success until API returns persisted paid state. Use lifecycle-safe interval stops on paid/expired/unmount, and advance five-minute countdown by actual five-second polling cadence rather decrementing one second per poll. Verify production web server serves newly built asset, not merely build succeeded.
9. **Test without real credentials.** Mock provider request/response and assert: OTP TTL, token fields not returned, session is encrypted, user A cannot verify or read user B's pending challenge, malformed JSON fields rejected, and upstream errors become safe JSON. For provider-owned validation, assert synthetic OTP text reaches mocked provider byte-for-byte and rejection prevents both profile lookup and session creation. Use real provider request only confirm sanitized status/shape when authorized.
10. **Deploy and verify.** Commit and push; pull exact commit on VPS; install with `npm ci --omit=dev`; build frontend production API URL; restart systemd service; inspect live Nginx site configs to confirm true web root directory before syncing build assets (`grep -rn 'root ' /etc/nginx/sites-enabled/`); run `node --check`, `nginx -t`, health, CORS preflight, and sanitized provider probe. Verify served asset bytes/headers when mobile Chrome may cache old builds.
- **Do not infer web root from project directory conventions.** Always inspect active web server configs (e.g. Nginx `root` directive) before syncing frontend artifacts; syncing to wrong directory leaves stale assets on public domain while build succeeds.
- **Do not ignore anti-fraud delivery suppression.** Upstream fraud filters frequently accept OTP dispatch calls with status 200 while silently dropping delivery if device risk tokens are truncated, missing, or malformed.
- **Do not hardcode single OTP transport channel.** Forward user's selected delivery channel (SMS, WhatsApp, email) through API adapter when upstream supports multiple channels.

## Failure patterns

- When a numeric OTP enables submit but the API rejects its format, confirm the deployed backend revision before suggesting a refresh, then test the UI, route schema, and adapter with dummy strings including a leading zero. Browser cache cannot fix an old server validator. If pending challenges are in memory, tell the user to request a new OTP after a restart.

- **Do not infer an endpoint from a successful-looking source string.** Verify the route from the production network; auth and data APIs can be split across hosts and route availability changes independently.
- **Do not return upstream error text blindly.** Provider responses can contain identifiers or operational details; map them to safe user messages and retain only bounded, sanitized diagnostics server-side.
- **Do not use an in-memory challenge store without acknowledging process topology.** It is tenant-safe inside one process but is lost on restart and does not work across multiple replicas; use encrypted shared storage when scaling horizontally.
- **Do not troubleshoot mobile `Failed to fetch` by editing UI repeatedly.** It is a transport-level symptom; inspect response status, CORS headers, preflight, API base URL, TLS, service logs, and cache before changing application logic.
- **Do not lock users in OTP entry when SMS fails or after server restarts.** If challenges are short-lived in memory, always provide explicit resend/reset endpoints and change-number actions, and automatically heal database `otp_pending` state back to `disconnected` when the memory challenge expires.
- **Do not gate legal or compliance documents behind authentication.** Public information routes (`/about`, `/privacy`, `/terms`) must be evaluated prior to login redirects, and unofficial third-party disclaimers (no affiliation with upstream provider and full user risk assumption) must be displayed prominently.

## Payment reconciliation

- For Izal’s GoPay gateway, store the base amount, reusable surcharge, full payable amount, and local transaction ID separately. When a total is reserved by an unpaid order, try the next surcharge and enforce uniqueness of the full payable amount per merchant across active orders, even across different base amounts and concurrent creation. Allow reuse after confirmed payment; retain provider transaction IDs for deduplication and send ambiguous late or duplicate payments to reconciliation. Create QRIS locally and poll actual GoPay Merchant transactions; this flow does not require manual invoice creation in the app.

- For Izal’s GoPay gateway, stop at creating QRIS payments, matching merchant transactions, and exposing payment status to the calling website. Do not assume a wallet or balance credit exists in the gateway; fulfillment and any balance changes are the calling website’s responsibility and out of scope unless explicitly requested.

- When porting a legacy gateway, trace QR generation, status polling, amount/time matching, and deduplication separately. A locally generated checkout ID used to scope claims does not travel to the provider merely because the README calls it a transaction ID; verify the QR payload and match predicate before claiming same-amount orders are distinguishable.

- Separate a provider transaction ID (deduplication) from a local payment ID and its unique payable amount (matching). For provider-created invoices, verify the actual creation endpoint and reference mapping before proposing automation. Treat APK class/field names and documentation of app features as leads, not proof that the gateway can invoke those features. Verify settlement evidence before marking a payment paid.

- For Izal's GoPay Merchant work, stay with the existing merchant flow rather than repeatedly proposing other providers. Distinguish a paid label that can be set manually from independently verified QRIS payment evidence; use the latter for automatic payment confirmation.
- Verify provider money units before enabling matching. Never infer rupiah versus minor units from magnitude, or try both until one matches: either can falsely settle a different order. Require an explicit unit contract backed by provider evidence and conversion fixtures; if sources disagree, report the unresolved unit assumption and keep settlement disabled until verified.

For allocator, poller, and database acceptance checks, read `references/payment-reconciliation.md`.

## APK/APKM static analysis

- Treat APK/APKM as untrusted input and analyze read-only; do not execute it or install it on the production host.
- For APKM, inventory the archive and analyze the complete split set when possible. `base.apk` alone may omit classes/resources present in ABI, language, density, or feature splits.
- With REA, open the exact absolute artifact path, retain Evidence IDs and limitations, and close sessions when finished. If a provider cleanup/setup failure occurs, follow the REA recovery guide rather than repeating identical calls.
- Static analysis can establish declared endpoints, headers, package metadata, and code paths; it does not establish runtime behavior or authorize extracting live credentials.

See `references/provider-compatibility.md` for the reusable provider probe and web transport triage checklist.
