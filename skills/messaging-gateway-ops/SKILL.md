---
name: messaging-gateway-ops
description: Use when debugging messaging gateways.
version: 0.1.0
author: Hermes
platforms: [linux]
metadata:
  hermes:
    tags: [hermes, gateway, telegram, messaging, systemd, connectivity]
---

# Messaging Gateway Operations

Diagnose Hermes messaging-platform gateways, especially Telegram, with evidence-first checks. Separate gateway process, platform transport, and message receive path; a running systemd unit does not prove bot usability.

## Procedure

1. Check service before changing configuration:
   ```bash
   systemctl --user status hermes-gateway --no-pager -l
   systemctl --user is-active hermes-gateway
   ```
   Treat `active (running)` as process health only, not Telegram health.

2. Read recent gateway evidence:
   ```bash
   tail -80 ~/.hermes/logs/gateway.log
   grep -iE 'telegram|reconnected|polling|receive path|timeout|connect|error' ~/.hermes/logs/gateway.log | tail -40
   ```

3. Classify Telegram state from log markers:
   - `Connected to Telegram (polling mode)`: transport connected.
   - `polling confirmed healthy: getUpdates progressing`: receive path confirmed.
   - `reconnected in degraded mode`: connection exists, but do not claim delivery works until `getUpdates` progresses.
   - Repeated `ConnectTimeout`, `ConnectError`, or reconnect cycles: network transport instability.

4. Test host Telegram API route independently:
   ```bash
   curl -4 -sS -I --connect-timeout 8 --max-time 12 https://api.telegram.org/
   getent ahostsv4 api.telegram.org
   ```
   A successful HTTP response proves basic HTTPS reachability only; it does not validate bot token or polling state.

5. If API route is intermittent, run short repeated probe:
   ```bash
   for i in $(seq 1 10); do
     date
     curl -4 -sS -o /dev/null -w '%{http_code} %{time_total}s\\n' --connect-timeout 8 --max-time 12 https://api.telegram.org/ || true
     sleep 2
   done
   ```
   Compare failures with gateway timestamps. Fix VPS routing, firewall, proxy, or upstream connectivity before changing Hermes config.

6. Restart only after collecting evidence:
   ```bash
   systemctl --user restart hermes-gateway
   ```
   Then verify recovery:
   ```bash
   grep -iE 'polling confirmed healthy|reconnected|timeout|error' ~/.hermes/logs/gateway.log | tail -30
   ```

7. Report components separately: service status, Telegram transport status, receive-path status, and unrelated MCP errors. Do not attribute every gateway log error to Telegram.

## Pitfalls

- Do not call gateway broken because systemd is active; service can stay alive while platform adapter repeatedly times out.
- Do not call Telegram usable from `Connected to Telegram` alone; require healthy polling/receive-path marker.
- Do not treat HTTP response from `https://api.telegram.org/` as bot validation; it checks network reachability, not credentials or updates.
- Do not restart first; capture logs and direct connectivity probe so transient network failures remain distinguishable from configuration errors.
- Do not chase unrelated MCP parse errors while diagnosing Telegram; classify by process, adapter, and transport first.
- Do not overwrite Telegram configuration while logs show intermittent transport timeouts; configuration edits cannot repair unstable network paths.

## Verification

Healthy result contains all independently:
- `systemctl --user is-active hermes-gateway` returns `active`.
- Gateway logs show Telegram polling connected.
- Logs show `getUpdates` progressing or equivalent receive-path confirmation.
- Direct API probes succeed consistently during verification window.
