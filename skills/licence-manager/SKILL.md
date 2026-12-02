---
name: licence-manager
description: "Use when modifying KedaiVPN License Manager."
---

# KedaiVPN License Manager

## Repositories and runtime

- License Manager repository: `/root/workspaces/licence-manager`.
- Production domain: `https://monitoring.kedaivpn.my.id`.
- Receiver source: `/root/workspaces/dynamic/api/server.js`.
- Receiver runtime: `/etc/nevermore-api/node/server.js` on the client VPS, service `api-backend`, port `5888`.

## Working procedure and scope

1. Inspect the relevant repository, routes, daemon, tests, and deployment branch yourself before asking Izal for file or function locations; repository analysis is part of the task.
2. Trace the complete state transition before editing: job creation/claim, SSH execution, log persistence, terminal status update, SSE completion, and UI rendering.
3. Make the narrowest requested change. Do not alter installer scripts, unrelated API authentication, or adjacent behavior while fixing one status transition.
4. Run focused tests for the changed path, then type-check/build as applicable.
5. Commit and push to the currently tracked/default branch; do not assume a `main` branch exists.

## Deployment convention

- Commit and push License Manager changes to GitHub; Vercel automatically rebuilds from the connected branch.
- Do not run a manual Vercel deployment or request Vercel device authorization unless Izal explicitly asks.
- Inspect `git status -sb`, upstream tracking, and the remote default/connected branch before changing branches or merging.
- Verify a clean push with branch tracking/status and the pushed commit hash.

## Auth and session separation (Admin vs Public)

- Admin auth: `/login`, cookie `admin_token`, protected paths `/admin-dynamic`, `/api/admin`. Redirects unauthenticated admin requests to `/login`.
- Public/user auth: `/publik/login` (Telegram OAuth / MiniApp), cookie `user_session`, protected paths `/dashboard`, `/public/install`, `/register`, `/api/client`.
- When handling session expiration (`401`) or user logout in client views (`/dashboard`, `/public/install`, `/register`) and middleware, always redirect to `/publik/login`, never `/login` (which is reserved exclusively for sysadmin console).
- Register all user-facing authenticated paths (`/dashboard`, `/public/install`, `/register`) in `userProtectedPaths` in `src/middleware.ts` so expired sessions redirect server-side before client components mount.

## Webhook and API authentication contract

Preserve compatibility between old installed servers and newer receivers:

- Sender: if a license has a non-empty `auth_key`, append it as the URL-encoded `?auth=...` query parameter.
- Sender: if `auth_key` is absent or empty, omit the auth query parameter entirely.
- Apply this behavior consistently to create/update, delete/ban, expiration cron, and webhook retry flows.
- Receiver: only the license callback may accept requests both with and without `auth`; scope the exemption explicitly to `/callback/licence`.
- Keep create, trial, delete, quota, status, and all SSH/VMess/VLess/Trojan API routes protected by the server auth key.
- Never remove a global authentication middleware merely to exempt one webhook route; either mount the callback before the middleware or add an exact-path exemption, because removing it exposes every downstream account-management route.
- Old receivers may still require `auth`; never switch the sender back to always omitting it while old installations exist.

## Remote-install completion

- Treat the persisted terminal success marker and the final job status as one idempotent transition. A target VPS may reboot immediately after printing success, so SSH exit code or a clean stream `close` cannot be the sole success signal.
- When the daemon recognizes the exact installer completion marker, persist its log first and then mark the job `success` through the daemon finish endpoint before relying on the SSH connection to close.
- Guard completion so stream `close`, connection `error`, and timeout cannot overwrite an already successful job or finish it twice.
- Keep the SSE contract terminal on `success`, `failed`, `cancelled`, and `needs_confirmation`; verify the UI receives `{ done: true, status: "success" }` and stops displaying `RUNNING`.
- Do not infer success from a broad word such as `completed`; use the installer’s unambiguous final marker to avoid treating intermediate setup messages as completion.

## Verification

- Run focused daemon tests, `npx tsc --noEmit`, and `npm run build` in the License Manager repository.
- For receiver authentication, test a matrix: callback without auth → 200; callback with auth → 200; protected route without auth → 401; protected route with invalid auth → 403; protected route with valid auth reaches its handler.
- For remote installation, simulate a success marker followed by abrupt SSH disconnect/reboot and assert the database has terminal `success` plus `finished_at`, the SSE stream closes, and the UI no longer shows `RUNNING`.
- Test error and timeout paths without a success marker to ensure they remain failures rather than false successes.
- Do not modify `setup.sh` or `set-br.sh` logic without explicit permission.
