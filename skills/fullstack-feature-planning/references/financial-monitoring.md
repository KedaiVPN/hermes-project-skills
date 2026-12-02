# Financial Monitoring Feature Planning

Use for admin dashboards showing user balances, transaction charts, or global transaction logs. Complete this analysis before choosing metric labels or writing queries.

## 1. Establish metric sources

- Read schema and migrations, then trace every balance writer and its ledger insertion. Search for `balance_transactions`, `reference_type`, `deductBalance`, `addBalance`, and direct balance updates; shared services alone may miss product-specific SQL.
- Compute current total user balance from the authoritative user balance column. Do not reconstruct it from retained ledger entries, because opening balances and deleted history can be absent.
- Define the included population explicitly: member/reseller, locked users, and deleted users. Keep current-balance cards independent of the chart's historical date filter unless a historical snapshot actually exists.
- Separate ledger movements from product orders. A debit may be a pending hold, a credit may be a refund, and an administrative adjustment is not customer revenue. Do not label gross credits/debits as omzet or profit.
- Trace both commit and rollback branches when explaining failed purchases. A committed debit followed by a committed refund contributes to both gross outflow and inflow even when the net balance change is zero; a rolled-back debit leaves no persisted movement. Refunds in a later reporting period do not cancel the original period's gross outflow.
- For dormant balances, sum current positive user balances with `NOT EXISTS` a qualifying ledger entry since the rolling inactivity cutoff. Keep this current-state metric independent of chart filters, specify whether refunds/admin adjustments reset inactivity, and count a transaction exactly at the cutoff as recent. Compare the cutoff with cleanup retention; removing older entries alone does not invalidate a recent-window absence check, but missing recent records does.
- Trace whether product ledger amounts represent full selling price, fees only, or holds. Use product status tables when proposing successful-sales metrics.
- Select one authoritative source per metric; join product records only for enrichment or status, rather than summing both order and ledger amounts and double-counting the same event.

## 2. Check historical completeness

- Inspect cleanup services, scheduled jobs, and deletion foreign keys before offering date ranges or all-time totals. Record the retention window and whether deleting a user cascades into transaction history.
- Treat a retention window as a maximum available horizon, not proof that every day is complete. Show actual availability or a clear limitation when records may already have been removed.
- If reports must outlive raw history, propose an explicit retention/archive or daily aggregation design. Do not silently disable cleanup or claim deleted history can be recovered.
- Keep descriptions usable when referenced accounts or products have been deleted; historical display must not depend entirely on surviving related rows.

## 3. Trace authorization and entry behavior

- Read token issuance and verification together. A valid JWT signature does not establish admin identity when user/admin tokens share a signing secret; require an appropriate token discriminator and/or authoritative admin lookup in the proposed design.
- Inspect initial active-panel state, successful-login resets, restored-session behavior, menu order, and eager fetching. Specify all changes needed to make the monitoring panel the actual landing page.
- Reuse existing UI/chart libraries after checking dependencies. Reuse presentation patterns from user logs only after checking their authentication, redaction, result limits, and category coverage.
- For Izal's monitoring layout, integrate period controls, collapsible advanced filters, a compact metric strip, and the chart within one analytics panel; keep the transaction log below as a separate panel. Use two metric columns on narrow screens and four when space allows. Avoid a standalone filter card plus multiple detached metric cards, because they fragment the requested overview.
- Make quick period presets apply immediately and reset pagination; keep draft custom filters distinct from applied filters. Show applied filter context when controls are collapsed so hidden category/search constraints do not make the chart misleading.

## 4. Design bounded API contracts

- Aggregate summary and chart data in SQL/backend; do not fetch every paginated user or transaction into the browser to calculate global totals. For presentation-only charts, first inspect the existing bounded aggregate response; derive client-side from already-returned summary counts when sufficient, and add no query, endpoint, or schema solely to repackage those counts.
- Separate summary, time-series, and paginated-log contracts so page changes do not recompute unrelated charts.
- Apply identical date/category semantics to chart and log, while labeling current-balance cards as current state.
- Define an explicit business timezone and use half-open timestamp ranges (`created_at >= start AND created_at < end`) to avoid overlapping boundaries and preserve index use. Check database session timezone as well as driver settings.
- Order log rows deterministically by timestamp and ID; validate page sizes, date ranges, directions, and category filters. Plan bounded pages and zero-filled chart buckets.
- Inspect existing indexes before proposing migrations; measure representative query plans against the actual database during implementation instead of asserting that an index is needed from schema inspection alone.

## 5. Preserve payment machinery during page separation

- When scope is dashboard/management separation only, add report readers in a separate module and leave OTP, session, polling, matching, expiry, and creation handlers untouched. Verify the existing backend after removing the new registration line equals the inspected baseline, and compare moved frontend handler/simulation bodies byte-for-byte; do not opportunistically fix known payment bugs.
- Distinguish order-cohort status counts (`created_at`) from successful settlement volume (`paid_at`) in UI labels. A payment created before the selected period but paid inside it legitimately appears in settlement volume but not order-cohort counts.
- Do not globally change MySQL connection timezone to fix reporting when payment writers are out of scope. Document historical DATETIME assumptions and require staging midnight-boundary reconciliation; read-only reports cannot establish production timestamp correctness from source alone.


- Keep redesigned dashboard and GoPay Management on separate nav shells. Reusing one sidebar without its dashboard-only modifier can cause duplicated navigation, styles, and active states on the management route; verify login, dashboard, and management routes separately after SPA deployment.


Report current behavior, reusable components/data, correctness limitations, proposed page layout, backend/frontend change points, and acceptance checks. Label choices such as default period, page size, and refresh interval as recommendations unless already specified.

After implementation is authorized, reconcile summary and chart aggregates with database queries, check chart/log filter agreement, test date boundaries and empty periods, and verify no-token, user-token, and admin-token access separately. Follow any repository-specific restrictions on builds, runtime tests, and service restarts. Repository-only analysis must state that live data, deployed schema, and runtime behavior remain unverified.
