---
name: vpn-account-limit-lifecycle
description: Use when managing VPN Xray/SSH account limits and expiry.
---

# VPN Xray & SSH Account Limit Lifecycle

Follow this workflow when implementing, debugging, or auditing Xray (VMess/VLESS/Trojan) and SSH multi-login IP autolock, bandwidth quota locks, account detail tables, delete menus, and automated expiry sweeps.

## 1. Isolate Lock Types and State Files

Keep multi-login IP autolock state strictly separate from bandwidth-quota lock state:

- **Quota lock**: `/etc/xray/limit/lock-{proto}` plus bandwidth/reset columns in `/etc/xray/limit/{proto}`.
- **IP autolock**: `/etc/xray/limit/ip-{proto}`, `/etc/xray/limit/iplock-{proto}`, `/etc/xray/limit/warn-{proto}`, and `/run/xray-iplock.lastscan`.
- **SSH autokill**: `/run/ssh-autokill/<user>.unlock`, `/run/ssh-autokill/<user>.warn`, `/run/ssh-autokill/lastscan`, and `/tmp/lock-<user>`.
- **Never clear `lock-{proto}` or reset column-5 bandwidth counters during IP auto-unlock.** Doing so silently unbans quota-exhausted users or wipes usage history.
- **Skip `iplock-{proto}` entries inside quota enforcement (`xray-limit.sh`).** Locked IP-violator blocks are already removed from `/etc/xray/config.json`; re-processing them in the quota daemon causes false state transitions.

## 2. Enforce 3-Layer IP Limit Resolution & 5-Minute 2-Strike AutoLock

When enforcing IP limits for both new and pre-existing website/API-provisioned Xray accounts, resolve the per-user limit in order:

1. Explicit limit in `/etc/xray/limit/ip-{proto}`.
2. Legacy API/limit column 5 in `/etc/xray/limit/{proto}` when in `1..100`.
3. Quota-tier fallback from column 4 when column 5 is `0` or `>100` (e.g., byte-reset counter): `0 GB` (SlowDNS) -> `0` (unlimited), `1-200 GB` -> `1`, `201-400 GB` -> `2`, `>400 GB` -> `4`.

- **Pitfall**: Never treat column 5 blindly as IP limit without checking the `1..100` bound — quota-tracking scripts also store `reset_bytes` (large byte integers) in column 5, which would otherwise disable multi-login enforcement.
- **Run `* * * * *` cron with 1-minute auto-unlock and 5-minute (`300s`) 2-strike scan**: Keep cron at `* * * * *` so expired locks unlock accurately every minute, while gating the multi-login scan to every `300s` (with `5s` grace) via `lastscan`. On Strike 1, record `warn-{proto}` / `<user>.warn` (TTL `900s`) and log `warning 1/2` / `WARN` with the offending IP list; on Strike 2 (still over limit on the next 5m check), remove the warning, lock the account, and log `LOCKED` with the offending IPs to `/root/log-xray-iplock.txt` / `/root/log-limit.txt` as user-facing proof. Clear `warn` whenever a user returns within limit or is unlocked, renewed, or deleted.
- **Pitfall**: On Strike 2 log-window scans (`xray-iplock.sh`), clamp the lookback floor to `min_ts = max(now_ts - window_sec, warn_ts + 1)` — scanning timestamps before `warn_ts` lets stale Strike 1 connections trigger a false Strike 2 lock.
- **Pitfall**: Remove `lastunlock` cooldown writes from menus, renew handlers, and daemons — the 5-minute interval between Strike 1 `WARN` and Strike 2 `LOCK` serves as the natural reconnect grace period.

## 3. Keep Delete Menus and Expiry Sweeps Complete

Locking an Xray account removes its client block from `/etc/xray/config.json`, so scripts that only read `config.json` or `/etc/expired-users.db` miss locked or orphaned accounts:

- **Combine active and locked accounts in delete menus**: Build selectable delete lists via the shared helper (`xray_list_deletable_accounts`) that unions `config.json` markers with `lock-{proto}` and `iplock-{proto}` entries, tagging locked rows `[LOCKED-QUOTA]` or `[LOCKED-IP]`, and purge `config.json`, `limit/*` (including `warn-{proto}`), `usage-*`, and `/etc/expired-users.db` on deletion.
- **Preserve expected function names across protocol menus**: Keep `function delws()` in `menu-vmess.sh`, `menu-vless.sh`, and `menu-trojan.sh` unless all menu dispatchers are updated together — renaming to `delvless`/`deltr` breaks menu invocation.
- **Sweep orphan/locked expired accounts in `xp.sh`**: In addition to `/etc/expired-users.db`, scan `/etc/xray/limit/{proto}`, `lock-{proto}`, `iplock-{proto}`, and `config.json` entries whose expiry date is `< YYYY-MM-DD`, purge all state (including `warn-{proto}` and SSH `.warn`/`.unlock`), and append to `/etc/expired-users-trash.db`.
- **Distinguish lock types across all status tables**: Check both `lock-{proto}` and `iplock-{proto}` in `DETAIL` tables (`xray_list_accounts_table`) and the User Bandwidth monitor (`cek-trafik.sh`), labeling `LOCKED (Quota)`, `LOCKED (IP)`, `LOCKED (Q+IP)` (when both files match the user), or `UNLOCKED` — checking only `lock-{proto}` causes IP-locked accounts to display `UNLOCKED` and quota locks to lack a reason label. When widening `STATUS` inside fixed 61-column (`58`-inner-char) TUI boxes, rebalance adjacent columns so borders stay aligned.

## 4. Respect Updater Activation Boundaries

- **Preserve SSH AutoKill (`/etc/cron.d/tendang`) state during `update.sh`**: Never force `tendang` from OFF to ON on existing servers during updates, because operators intentionally disable SSH AutoKill on some nodes.
- **Default Xray IP AutoLock in `update.sh` / `setup.sh`**: Install `/usr/bin/xray-iplock`, `/etc/xray/autolock-duration.conf` (`5`), `/etc/xray/limit/warn-{vmess,vless,trojan}`, and `/etc/cron.d/xray-iplock` active by default unless `/etc/xray/autolock-disabled` exists.

## 5. Diagnose Lock & AutoLock Failures

Before modifying lock code when an operator reports stuck locks or undetected multi-logins:

- **Account did not auto-unlock**:
  1. Check `/root/log-xray-iplock.txt` (`locked Nm` vs `unlocked` timestamps) and `/etc/xray/limit/iplock-{proto}` to verify whether `xray-iplock` already unlocked the user on time and re-locked them after a later 2-strike cycle (common with mobile CGNAT rotating IPs).
  2. Check `/etc/xray/limit/lock-{proto}` to see whether the user is actually **quota-locked** (`lock-*`) rather than IP-locked (`iplock-*`).
  3. For SSH, inspect `/etc/cron.d/tendang` and `passwd -S <user>` — SSH AutoKill may be intentionally disabled on that host.
- **Multi-login users not getting locked**:
  1. Check `/run/xray-iplock.lastscan` timestamp parity, `/etc/xray/limit/warn-*` sizes, and `/root/log-xray-iplock.txt` for repeated `warning 1/2` entries with zero `locked` entries.
  2. Check `/etc/cron.d/cleaner` and `/usr/bin/cleaner` (`logcleaner.sh`): a `*/2 * * * *` job running `find /var/log/ -name '*.log'` and `echo > $log` wipes `/var/log/xray/access.log` at `:00` of every even minute. Because a 5-minute scan alternates odd -> even minutes, every Strike-2 even-minute scan hits a freshly truncated 0-byte `access.log`, sees 0 IPs, and clears `warn-*` in an infinite `warning 1/2` loop.
  3. Check `/var/log/ws-stunnel.log` and `/var/log/auth.log` for the same 2-minute truncation: wiping `ws-stunnel.log` erases `CONNECT|<port>|<real_ip>` mappings for SSH-over-WS sessions older than 2 minutes, and wiping `auth.log` breaks Dropbear username resolution (`UNKNOWN`) once `journalctl -u dropbear` rotates under brute-force traffic.

## 6. Reserve Xray Local Ports Against Ephemeral Self-Connect

Xray local inbounds (`10001-10008`) and API port (`10085`) fail to restart with `bind: address already in use` when `net.ipv4.ip_local_port_range` overlaps `10000-10100` (e.g., `10000 65000`):

- **Mechanism**: While Xray restarts under live Nginx/HAProxy traffic, an outbound local connect to `127.0.0.1:10002` can select `10002` as its own ephemeral source port, forming a kernel TCP self-connect (`127.0.0.1:10002 <-> 127.0.0.1:10002`) with no owning listener until systemd hits `Start request repeated too quickly`.
- **Diagnose before editing config**: If `ss -tlnp` shows nothing listening on the failing port, check `ss -tan | grep <port>` for `ESTAB`/`TIME-WAIT` self-connect pairs and `sysctl net.ipv4.ip_local_port_range`. Remember `xray run -test` only checks config syntax (not socket binding), and `python3 -m json.tool` fails on `#vmess`/`#vless` comment lines that Xray's JSONC parser accepts normally.
- **Fix**: Strip conflicting `ip_local_port_range` / `ip_local_reserved_ports` lines from `/etc/sysctl.conf`, write `/etc/sysctl.d/99-xray-ports.conf` with `net.ipv4.ip_local_port_range = 11000 65000` and `net.ipv4.ip_local_reserved_ports = 10000-10100`, apply via `sysctl -w`, then run `systemctl reset-failed xray && systemctl start xray`.

## 6b. Upgrade Xray-core Safely & Keep Real-IP / Access-Log Parsing Compatible

When upgrading Xray-core (`v24.x` -> `v25.x`/`v26.x`), updating `config.json` templates or migrations, or diagnosing empty live-login output:

- **Require `sockopt.trustedXForwardedFor` on WS/gRPC inbounds behind Nginx**: Starting in Xray `v25.12.8+`, WS and gRPC servers ignore `X-Forwarded-For` from local reverse proxies (`127.0.0.1`) unless `streamSettings.sockopt.trustedXForwardedFor` includes `["X-Forwarded-For"]` — without it, `access.log` and `statsonlineiplist` record every proxied user as `127.0.0.1`, breaking IP-limit detection.
- **Account for `statsonlineiplist` API capabilities by version**: `statsonlineiplist` requires `v25.2.18+` (with `-email <user>` only), while the `-all` flag requires `v26.4.13+` (`v25.9.5+` also fixes stale `OnlineMap` retention after disconnect). Keep `-email` fallback only for small warned subsets when `-all` is unsupported.
- **Match optional sub-seconds and transport prefixes in `access.log` parsers**: Xray `v26+` writes microsecond timestamps (`YYYY/MM/DD HH:MM:SS.ffffff`) and emits `from IP:0`, bare `IP:0`, or `tcp:IP:0`. Regexes (`xray-account-detail.sh`, `xray-iplock.sh`) must include `(?:\.\d+)?` after seconds and `(?:from\s+)?` before the source token, then strip `tcp:`/`udp:`, brackets, ports, and `::ffff:` — omitting `(?:\.\d+)?` causes live check-login menus and log fallbacks to return zero matches.
- **Migrate JSONC non-destructively and gate binary replacement on `xray run -test`**: When upgrading Xray in `update.sh`, inject `policy.levels.0.statsUserOnline` and `trustedXForwardedFor` via text-aware edits preserve `#vmess`/`#vless`/`#trojanws` client markers intact, run `<staged_xray> run -test -config /etc/xray/config.json` before overwriting `/usr/local/bin/xray` and restarting `xray`. Avoid `if python3 - <<'PY' ...; then` in Bash updaters (putting `; then` on heredoc opener raises syntax error); capture exit codes via `py_rc=0; python3 - <<'PY' ... || py_rc=$?`.
- **Align login-check menus (`xray_check_user_logins`) with `xray-iplock` device evaluation**: Raw `access.log` IP lists mislead operators when CGNAT `/24` rotations, IPv6 `/64` privacy addresses, or dual-stack sessions display 2+ IPs without locking. Evaluate `statsonlineiplist` (`[LIVE]`, TTL `90s`) first, fall back to `access.log` (`[LOG]`, filtering loopback/unspecified IPs), and show `~est/limit HP`, pattern (`SINGLE`, `CGNAT /24`, `IPv6 /64`, `DUAL-STACK`, `LIVE+LOG`, `CGNAT CONC`, `MULTI-NET`), and `WARN 1/2` / `OVER LIMIT` / `SAFE` status using active `autolock-mode.conf` (`balanced`/`strict`) rules; update login-check unit tests with mock `statsonlineiplist` and public-IP fixtures when changing output format.

## 7. Emit & Format Account Status Notifications

- **VPS webhook emitter (`/usr/lib/status-notif.sh`) & menu**: Manage `/etc/nevermore-api/status-notif.conf` via `api-modules/api-status-notif.sh` wired to `[19] NOTIF STATUS ACCOUNT` in `menu4.sh` (replacing `[19] TENDANG` while keeping `/usr/bin/tendang` and its cron active). Call `send_account_status_notif` from `tendang.sh`, `xray-iplock.sh`, `xray-limit.sh`, `menu-{ssh,vmess,vless,trojan}.sh`, and `api-modules/api-{ssh,slowdns,xray}-renew.sh`.
- **Keep hooks non-blocking & deduplicated**: Run `curl` in a background subshell (use `STATUS_NOTIF_SYNC=1` only in tests/menu probe). On renew, emit `unlocked` (`reason: "renewed"`) only when the account was actually locked beforehand. In `tendang.sh`, gate `autolock_expired` on `rm "$unlock_file"` exit status so Phase 0 cron and the background `sleep` subshell never double-notify.
- **Pitfall (Bash `{}` default expansion)**: Never write `local detail_json="${7:-{}}"` — bash consumes the first `}` as the end of `${...}` and leaves a trailing `}` that breaks JSON parsing. Write `local detail_json="${7:-}"; [[ -z "$detail_json" ]] && detail_json='{}'`.
- **Website receiver & Redis DB 3 (`website-kedai-ssh`)**: Mount `POST /api/webhooks/account-status` before `globalApiLimiter` with its own limiter; authenticate `server_domain` + `auth` via `crypto.timingSafeEqual` against `Server`; query `vpn_account LEFT JOIN users` for `user_id`, `web_username`, `ip_limit`, and `quota`. Store `acct_`-prefixed notifications in Redis DB 3 (`REDIS_DB=3`, `enableOfflineQueue: false`, 24h TTL preserved on `markAsRead`). Merge Redis notifications into `GET /api/messages` only when `?page=` is absent (keeping banner queries MySQL-only) and sum unread counts in `GET /api/messages/unread-count`.
- **Required notification content**: Every lock/unlock message must display **website username**, **VPN account username + protocol**, **server name**, and **explicit reason**:
  - `multi_ip` lock: include **IP limit** and **all detected IPs** (`ips`).
  - `quota` lock: include **quota limit (GB)** and **formatted quota used** (`used_bytes`).
  - `unlocked` (`autolock_expired`, `renewed`, `manual`): include unlock context (previous lock reason / new quota if present) plus an **explicit warning not to multi-login above the IP limit again**.
  - Render `msg.content` with `whitespace-pre-line` in `MessageCenterModal.tsx` so structured lines do not collapse into a single paragraph.

## 8. Test and Verify Deployments

- Write isolated mocked bash tests under `tests/test_*.sh` covering state isolation, 3-layer limit resolution, 5-minute 2-strike warn->lock with IP logging, `warn-*` cleanup, locked-account listing/deletion, orphan expired cleanup, and `status-notif.sh` payload/wiring.
- When `redis-server` or frontend builds are disallowed on the working host, verify Redis DB 3 and Express webhook logic with `node --check` and an isolated Node harness using an in-memory Redis mock and `Module._load` pool mock instead of installing Redis locally.
- Run `bash -n` on every modified script and execute `for t in tests/test_*.sh; do bash "$t"; done` before committing and pushing.
- After `scp` or updating a live VPS, run `chmod +x` on updated `/usr/bin` / `/usr/lib` targets, verify `bash -n` remotely, exercise `/usr/bin/xp` and table/delete helpers if safe, and confirm `systemctl is-active xray`.
