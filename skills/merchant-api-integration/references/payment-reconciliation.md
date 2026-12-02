# Payment reconciliation acceptance checks

These are implementation and review requirements, not a claim that any particular adapter has passed them.

## 1. Define the payment contract

Keep local transaction ID, integrator order ID, base amount, surcharge, full payable amount, merchant identity, and provider transaction ID distinct. Return payment status to the caller; never add a wallet or fulfillment side effect to a gateway-only task.

Define idempotency conflicts on both order ID and request payload. Repeating a request must return the same payment; reusing its key for a different order or amount must fail explicitly.

## 2. Allocate totals under concurrency

Reserve the full payable amount per actual merchant account, not globally across unrelated merchants. Serialize allocation for the same merchant and enforce the reservation invariant in durable storage. Two concurrent requests against an empty reservation set must not both choose the same total; a pure allocator unit test does not establish database concurrency safety.

Test two equal base amounts, different bases producing the same total, pool exhaustion, concurrent creation, and reuse after confirmed payment. Keep expired-but-unconfirmed reservations quarantined according to an explicit late-payment policy; changing a payment label to expired must not silently make an old QR safe to reuse. Amount-only matching cannot identify a second payment made against an old QR after reuse; expose ambiguity rather than promising perfect attribution.

## 3. Read the merchant feed

Use one bounded poll loop per merchant, shared by scheduler and any manual refresh. Status reads should normally read persisted state, not start an independent provider request for every browser/order. Prevent overlapping refresh-token rotations and respect upstream backoff/rate-limit signals. Poll relevant pending/reconciliation windows and page the feed; distinguish an unsupported response shape or incomplete pagination from an empty successful result.

Normalize money with an explicit provider unit contract and exact integer arithmetic. Validate currency, merchant scope, stable transaction ID, payment method, and successful settlement status. Never truncate fractional amounts to manufacture a match. Use real provider fixtures only after redacting identifiers and secrets, or build clearly labeled synthetic fixtures.

## 4. Persist matching atomically

Fetch upstream data before opening short database transactions. Recheck ownership, reservation, payment state, and provider-ID deduplication inside the transaction. Scope deduplication to the provider's actual merchant/ID uniqueness contract. Convert provider ISO-8601 timestamps explicitly to the database column's accepted type before writing; MySQL DATETIME rejects ISO `T...Z` values, so persist a `YYYY-MM-DD HH:mm:ss.SSS` value and test both `Z` and offset timestamps. Test row locking with explicit BEGIN/COMMIT; SELECT FOR UPDATE in autocommit is not a durable lock across later updates.

Prevent concurrent matching and allocation from racing. Do not let repeated provider rows settle a reused total. Define how multiple candidate transactions and late-arriving history are reconciled. Query time bounds and helper time bounds must agree, especially after nominal reuse; generous clock-skew buffers can accidentally match a prior payment.

## 5. Trace an unconfirmed payment across production layers

For a user report that a payment remains pending after they paid, investigate the exact local payment ID, not just the amount or screenshot. Read the row's base amount, surcharge, payable amount, status, created/expires times, and provider transaction fields without exposing identifiers unnecessarily. Fetch the provider feed read-only from the same production environment and report only redacted transaction attributes: settled status, payment method, converted amount, and timestamp. Run the production normalization/matching predicates against the row. Then inspect polling cadence, scheduler failures, and database errors; an HTTP health check does not prove the poller or settlement write works.

A decisive regression check must follow a real or controlled provider settlement through all boundaries: provider row is returned → normalization yields settled QRIS with the expected minor-unit conversion → exact time/amount predicate matches one pending local row → timestamp is converted for MySQL DATETIME → update affects one row → authenticated status endpoint returns `paid`. Distinguish evidence that the feed contains a settlement from evidence that the database and browser received the paid state.

When manually reconciling an already paid provider transaction after fixing persistence, query the provider again, require the same strict tenant/merchant, settlement status, amount, and payment-window checks, then update the specific pending payment atomically with provider transaction ID deduplication and audit. Never mark paid from a screenshot or user's assertion alone. Verify the database row and the exact authenticated status endpoint afterward.

If production reports the database row as paid but the browser still shows pending, investigate in order: exact authenticated status URL and response for that transaction; session ownership; browser network response; polling promise/error handling; React state update and render branch; then served HTML/JS asset hashes and cache headers. Do not create another transaction or alter settlement logic until the server-side status response is established. A passing build is not a deployment check: verify the live HTML references the expected hashed asset, fetch that asset over HTTPS and check for the changed UI marker, and verify health. A paid UI must replace the QR and payload, not just change a status badge; the paid-state test should assert the QR is absent and success feedback is present.

## 6. Verify migration and runtime paths

Adding fields to CREATE TABLE IF NOT EXISTS does not upgrade an existing table. Add a versioned additive migration for existing installations and an explicit backfill for derived API-key lookup hashes. Run migrations twice on a disposable database, check existing keys still authenticate, and test tenant isolation, duplicate settlement, idempotency, expiry, and concurrent allocation against real MySQL.

Exercise existing QRIS save/login routes after wiring payment routes; syntax checks do not detect a deleted schema declaration referenced only at request time. Keep expected fixtures fixed while fixing production behavior; change tests only when a documented contract intentionally changes. Distinguish passing mocked provider tests, real database integration tests, a live read-only provider probe, and an actual paid checkout in the delivery report.
