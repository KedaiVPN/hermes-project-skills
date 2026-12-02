---
name: fullstack-feature-planning
description: Plan database-backed features in full-stack apps.
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Full-Stack, Feature Planning, Database Schema, Analysis, React, Node.js, TypeScript]
    related_skills: [codebase-inspection, github, systematic-debugging]
---

# Full-Stack Feature Planning

Systematic workflow for understanding how to add a database-backed feature in a full-stack application before writing code. Use when the user asks to add a feature that requires schema changes, new API endpoints, or frontend forms.

## When to Use

- User requests a new feature with database field additions
- Feature involves backend API changes + frontend UI changes
- User asks to add a column/field to an existing entity
- Multi-layer change: schema → backend → frontend

## User Preference (Izal-Specific)

**Establish product intent from the conversation and project artifacts BEFORE proposing implementation.** For an ongoing project, recover the original brief and inspect its README/spec/current implementation; do not substitute generic feature ideas for the established purpose. State the inferred goal and how the requested change supports it, then ask a focused clarification only if a genuine ambiguity remains. Do not ask the user to restate context you can recover.

**Validate understanding BEFORE implementing** non-trivial features. Present a concise, project-specific understanding of what exists, what should change, and the expected workflow. Wait for user confirmation before writing code.

For bug fixes or simple changes → implement directly without asking.
For schema changes or new features → discuss understanding first.

**Respect question-only scope.** When Izal asks whether behavior is possible or explicitly asks for an explanation first, inspect the relevant implementation and answer before editing or pushing; capability questions do not by themselves approve a feature change.

**Keep execution foreground when requested.** Perform repository implementation directly in the current session rather than delegating to background agents; avoid multiple writers on the same checkout because concurrent commits and edits invalidate the inspected baseline.

**Separate verified implementation from scaffolding.** When a third-party adapter, credential flow, or production dependency cannot be exercised, isolate it behind an explicit adapter boundary and report the exact unimplemented path; never describe a platform as complete when a core endpoint intentionally returns a placeholder status.

## Analysis Workflow

Follow this order to build a complete picture:

### 1. Clone/Locate Repository

```python
import subprocess, os
url = 'https://github.com/USER/REPO.git'
dest = '/root/.hermes/cache/scratch/REPO'
os.makedirs(os.path.dirname(dest), exist_ok=True)
subprocess.run(['git', 'clone', '--depth', '1', url, dest], timeout=120)
```

Use scratch directory to avoid polluting working directories.

### 2. Analyze Database Schema FIRST

Locate and read the schema definition:

```bash
# Common locations
backend/db/init.sql
backend/migrations/*.sql
prisma/schema.prisma
sequelize/models/
typeorm/entities/
```

Identify:
- The target table name and existing columns
- Column types, constraints (NOT NULL, DEFAULT, etc.)
- Related tables (foreign keys)
- Existing optional vs required fields

### 3. Check Backend Routes & Controllers

Find how the entity is currently created/updated:

```bash
# Common patterns
backend/routes/<entity>.js
backend/controllers/<entity>Controller.js
api/routes/
src/routes/
```

Read:
- POST endpoint (create) — what fields are accepted?
- PUT/PATCH endpoint (update) — validation logic?
- GET endpoint — what fields are returned?

Look for similar optional fields as reference (e.g., `url_monitoring`, `ip_server`).

### 4. Check Frontend Forms

Locate the add/edit forms:

```bash
# Common patterns (React/Vue/Angular)
src/pages/<Entity>Dashboard.tsx
src/components/<Entity>Form.tsx
components/admin/
pages/admin/
```

Identify:
- Form structure (react-hook-form, Formik, native)
- How optional fields are rendered
- Validation rules (required, pattern matching)
- Default values

### 5. Check Data Display (User-Facing)

Find where the data is shown to end users:

```bash
# Search for field usage
src/components/<Entity>DetailModal.tsx
src/pages/<Entity>Detail.tsx
src/types/<entity>.ts
```

Understand:
- How existing optional fields are displayed
- Conditional rendering logic
- Fallback values when field is empty

### 6. Search for Similar Patterns

Use `search_files` to find how similar optional fields are handled:

```bash
search_files pattern="url_monitoring|ip_server" path=./src
search_files pattern="optional.*field|nullable" path=./backend
```

This reveals conventions: naming, validation, display patterns.

### 7. Plan Monitoring and Dashboard Features

For balance, transaction, or financial dashboards, follow [references/financial-monitoring.md](references/financial-monitoring.md) before proposing metrics or endpoints. Trace authoritative balances, ledger writers, product statuses, cleanup retention, and authorization; similar-looking transaction records can represent different events.

When changing the landing panel, inspect initial state, post-login resets, session restoration, menu ordering, and data-loading effects together — changing only the initial tab can still send newly logged-in admins to the old panel.

For repository work authorized after analysis, use one foreground worktree and re-check `git status`, branch, and `origin` immediately before edits. Another process or collaborator may publish the planned feature while analysis is in progress; fetch and inspect the new commit before continuing, preserve user changes, and avoid recreating or pushing duplicate work. When reviewing partial implementation, map frontend URL → Express mount → router path → auth middleware as one chain; remove competing route mounts only after confirming the canonical mount and token type. Keep the final diff scoped to the fix, run syntax checks for edited JS/TSX and `git diff --check`, and report clearly whether changes are local, committed, or pushed.

For Izal's VPS-hosted repositories, do not start a dev server or use `localhost`/`127.0.0.1` as a UI verification path: the server is remote from the user's device, so the result is not practically reviewable there. Verify syntax, route wiring, data-flow logic, and targeted TypeScript diagnostics, then commit and push to GitHub for Izal to pull and test manually on staging. Stop any dev processes started during investigation before handoff.

For analysis-only requests, report verified repository findings separately from proposed defaults and live-system unknowns. Do not change code, run migrations, restart services, or imply that repository inspection verified production data.

## Presenting Understanding

Structure your response:

1. **Konteks Current** — what exists now (schema, routes, forms)
2. **Fitur Baru yang Diminta** — what user wants added
3. **Flow Diagram** — how data flows from DB → Backend → Frontend → User
4. **Pertanyaan untuk Clarity** — ask about:
   - Field name (consistency with existing conventions)
   - Data type and constraints
   - Validation rules (format, length, required when?)
   - Display logic (where shown, fallback if empty)
   - Any conditional behavior

**Format in Indonesian** for Izal. Use clear sections, bullet points, and code examples.

## Guided Planning Flows: Edit-Existing vs New Project

Applies whenever a task is gated by an AI-generated questionnaire (planning wizard, tech-stack picker, PRD intake). See [references/planning-flow-modes.md](references/planning-flow-modes.md) for the concrete heuristic function, response contract, and verification commands.

- **Branch on task type BEFORE generating questions.** A task that edits an existing script/repo/project must never be asked frontend, backend, database, API, or payment-gateway questions — those only make sense for greenfield work. Asking stack questions about "tambah fungsi ke installer script" is the failure the user reports as "pertanyaannya generik".
- **Return an explicit discriminator, do not infer in the UI.** The analyze endpoint returns `planning_type` (`contextual` | `tech_stack`) plus the matching `questions` / `categories` array and an empty array for the other. One wizard component renders the matching sub-form and branches its submit mutation from that field.
- **Detection order:** explicit user choice (selected profile / `project_id` / workspace mode) is authoritative; keyword heuristics are the fallback. Edit verbs (`edit`, `update`, `ubah`, `modifikasi`, `tambah`, `hapus`, `ganti`, `perbaiki`, `fix`, `patch`, `refactor`, `optimasi`, `tuning`, `debug`) ⇒ contextual. Explicit greenfield phrases (`buatkan website`, `bikin aplikasi baru`, `from scratch`, `project baru`) override back to `tech_stack` even if an edit verb also appears.
- **Contextual questions are scoped to the change, not the product:** target file/function/script, exact values or parameters to apply, which point of the existing flow the change hooks into, and how success is verified/logged. Reuse numbers the user already stated in the description inside the placeholders.
- **Reuse the existing PRD path.** Contextual answers submit as `qa_history` to the existing generate-PRD endpoint; do not add a second document pipeline for the new mode.
- **Keep a profile selector on the task-creation form.** The chosen profile becomes the lead planner and its questions must match the task type; the form's field list and the backend request model must be updated together.
- **UI copy stays short and Indonesian.** One-word category labels (Frontend, Backend, Database, API, Autentikasi, Payment Gateway) — no long parenthetical names. No emoji in any user-visible string.

## Common Pitfalls

- Do NOT start coding before user validates understanding. Feature additions with schema changes require alignment on naming, validation, and behavior. Coding first wastes time if assumptions are wrong.
- Do NOT answer a project-direction question with generic options before recovering the original product brief and inspecting the project's own README/spec; otherwise suggestions can contradict the dashboard's intended role and force the user to repeat prior context.
- Do NOT assume field names. Ask if unclear — consistency matters (e.g., `domain_cloudfront` vs `cloudfront_domain` vs `cf_domain`).
- Do NOT skip the display logic check. A field added to DB/backend but not shown to users is incomplete.
- Search for SIMILAR fields first before inventing patterns. Existing optional fields show the project's conventions for nullable columns, form validation, and conditional rendering.
- Clone to scratch directory (`/root/.hermes/cache/scratch/`) to avoid polluting working directories and conflicting with live projects.
- SQLite CHECK constraints cannot be updated via `CREATE TABLE IF NOT EXISTS` — when expanding an enum or `CHECK(status IN (...))` on an existing table, existing tables will reject new values unless an explicit migration or table recreation is performed.
- Do NOT expose unauthenticated endpoint execution to public ports — check endpoint exposure, authentication, and execution privileges before allowing web clients to spawn server processes. If the user explicitly authorizes temporary development exposure, keep that scope explicit and flag the required protection before production.
- Before editing a large route file, search for existing route decorators and inspect the full target region; patching against a similar nearby route can replace or duplicate a different endpoint.
- Match every request-model field access in handlers to the declared Pydantic model, then exercise the request through the running app; `py_compile` cannot catch runtime model attribute mismatches.
- Verify the complete flow with HTTP responses and persisted state (create → generate → review → approve); do not report a step as successful based only on syntax checks or a successful neighboring endpoint.
- When adding a route, verify both its registration and the existing routes in that section remain present after the patch, then restart the service and check the route directly.
- Distinguish user-authorized development data loss from an implicit migration strategy: preserve a backup and validate schema/foreign-key behavior unless the user explicitly accepts the reset or loss.
- Update the frontend TypeScript interface in the SAME pass as the backend response model. Adding a field backend-side alone leaves `Property 'x' does not exist on type 'Y'` (TS2339) that surfaces only at `npm run build` — curl against the live API still returns 200, so a backend-only check reports success while the UI build is broken.
- Mark newly added response fields optional (`field?: T`) in the shared TS type and guard their rendering (`{a && b && (<span>{a}</span>)}`). A field supplied by only one mode of a discriminated response renders literal `undefined` in the other mode.
- Restart the systemd service after every backend edit before curling it. The old process keeps serving the previous response shape, which makes a correct patch look wrong or a stale one look applied.
- Verify a discriminated flow against the live API in BOTH modes — one edit-type task and one greenfield task — and confirm the discriminator and the question arrays flip. A single-mode check does not prove the branch works.
- When task creation must enter a review/planning modal, propagate the created entity returned by the create mutation through an explicit `onTaskCreated(createdTask)` callback to the page-level modal state. Do not rely only on query invalidation: refetching updates the board but does not select the new task or open its planning step.
- Preserve task-creation sequencing in the success callback: invalidate the task query, reset the composer state, then set the planning task ID and switch views if needed. This prevents the review modal from opening against stale task data or being obscured by the composer view.
- For a narrowly scoped UI-only cleanup, inspect the owning component and remove only the explicitly named copy/control; audit now-unused imports and handlers, and preserve adjacent status indicators, data loading, and other interactions. Add a focused regression test for the removed copy/control so a later refactor cannot silently restore it.
- When a React render throws `TypeError: Illegal constructor`, inspect capitalized JSX identifiers that are neither imported nor locally declared before blaming the browser API: an unbound JSX name can resolve to a same-named global constructor (such as `window.Navigation`), which React then tries to instantiate as a component. Reuse the actual exported component and add a regression assertion that the JSX symbol is imported or locally defined.
- For staging a Vite frontend, inspect the generated `index.html` for the exact hashed JS/CSS names before copying artifacts; deploy those files and switch `index.html` atomically, then verify public asset HTTP status and content hash against the local build. Copying a whole output directory into a pre-existing staging directory can nest the build and leave the live index pointing at old assets. Also verify the deployed bundle's configured API origin and test routes separately; HTTP 200 for the SPA shell does not prove authenticated rendering or client-side navigation works.
- Frontend assets on Izal's VPS are cached (max-age=14400): after a rebuild, state that a hard refresh is needed instead of re-editing when the change "did not apply".
- When making optional fields at the database/backend level, update validation to require the field with the higher constraint OR explicitly pass a fallback (null/empty-string) — Pydantic `Field(default=None)` defines the schema default when the key is absent from the request, but `None` passed to a NOT NULL column will fail at insertion unless the handler generates a replacement value before the query.
- Auto-generate missing required fields from supplied data when the schema mandates them but the request model allows omission — extract the first line or first N chars from a long-form user-supplied field as a fallback title/summary/name before INSERT so the database constraint is satisfied without forcing frontend input.

## Implementation Verification After Approval

Once the user has approved the feature scope (or explicitly said to proceed):

1. Implement the agreed layer in order: migration/schema → request/response models → backend handlers → frontend contract/UI.
2. Before patching route code, inspect nearby route definitions and search for duplicate paths; use context-rich patches and review the diff for unintended removals.
3. Check each handler’s payload references against the actual Pydantic model fields. Exercise the endpoint with a representative valid request and an invalid/not-found case.
4. Apply the repository's verification policy first. For Izal's VPS-hosted repositories, perform syntax checks, static route/auth/data-flow review, and diff review; do not run builds, dev servers, or service restarts unless explicitly requested. Push authorized changes and leave manual runtime/visual testing to his staging server. Where runtime verification is authorized, verify returned fields, status transitions, and persisted records—not just HTTP 200.
5. Only claim completion for behavior that was actually exercised end-to-end; state any untested layers or remaining security work explicitly.
6. For intentionally public development endpoints, document that exposure as temporary and include an explicit production gate to put authentication/reverse-proxy protection in place.

## Example Session Output:
```markdown
Oke Iz, sudah saya analisis repository **website-kedai-ssh**.
## Technology-Specific Notes

### Node.js + Express + MySQL/PostgreSQL

- Schema: `backend/db/init.sql` or migration files
- Routes: `backend/routes/*.js`
- Add field to both INSERT and UPDATE queries
- Use `field || null` for optional values in SQL

### React + TypeScript

- Types: `src/types/*.ts` — add field to interface
- Forms: Update `defaultValues` in `useForm()` hook
- Optional fields: `field?: type` in TypeScript interface
- Conditional render: `{server.field && (<Component />)}`

### Prisma

- Schema: `prisma/schema.prisma`
- Optional fields: `field String?` (note the `?`)
- Run `prisma migrate dev` after schema change

## Example Session Output

```markdown
Oke Iz, sudah saya analisis repository **website-kedai-ssh**. 
Sebelum saya mulai coding, mari kita diskusikan pemahaman saya:

## Pemahaman Saya:

### 1. Konteks Current (Sudah Ada)
- Tabel Server punya field: domain, auth, nama_server, ip_server (optional)
- Admin form sudah handle optional fields

### 2. Fitur Baru yang Diminta
- Tambah field "Domain Cloudfront" di form add/edit server (optional)
- Saat user buat akun VPN, tampilkan cloudfront domain jika terisi

### 3. Flow
Admin input cloudfront domain → Simpan ke DB → User buat akun → 
Backend include cloudfront di response → Frontend tampilkan

### 4. Pertanyaan untuk Clarity:
1. Nama field: `domain_cloudfront` atau `cloudfront_domain`?
2. Tipe: VARCHAR(255) NULL?
3. Validation: harus valid domain? Format khusus?
4. Di mana ditampilkan di user account detail?

Faham gak dengan pemahaman saya?
```

## When NOT to Use This Skill

- Simple bug fixes → implement directly
- One-file changes → no planning needed
- User explicitly says "just do it" → skip validation
- Refactoring existing code → different workflow
