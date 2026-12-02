---
name: 9router-gateway-ops
description: Operate and troubleshoot the 9router LLM gateway service.
version: 0.1.0
author: Hermes
platforms: [linux]
metadata:
  hermes:
    tags: [9router, gateway, llm-routing, systemd, hermes, vps]
---

# 9router Gateway Ops (Izal's VPS)

Run, verify, and model-switch **9router** — the local LLM gateway on port `:20128` that Hermes itself uses as its model backend. This skill does NOT cover general systemd debugging (see `systemd-service-restart-loop`) or nginx/HTTPS exposure (see `vps-web-deployment`); it covers 9router-specific operation: service health, combo-based model switching, and the self-referential restart trap.

**Critical invariant:** Hermes' own model connection runs through 9router (`base_url http://127.0.0.1:20128/v1`). Any 9router restart momentarily kills the assistant's model connection — always do it in ONE atomic command that only returns after port `:20128` is listening again.

## When to Use

- "9router mati / restart loop / gak jalan" — diagnose the service
- "ganti model ke Hermes / ApikeyFree / <model>" — switch the model Hermes uses via 9router
- "tambah model dari 9router ke Hermes" — register new models in Hermes' `custom_providers`
- "cek 9router sehat?" — health check before blaming the model
- "log 9router" — read routing logs to see which upstream actually served a request

## Prerequisites

- 9router installed at `/root/.local/share/mise/installs/node/lts/lib/node_modules/9router/cli.js` (binary `9router` on mise PATH)
- systemd unit `/etc/systemd/system/9router.service` (enabled, active)
- Hermes home `/root/.hermes`, config `~/.hermes/config.yaml`, secrets `~/.hermes/.env` (contains both `HERMES_CUSTOM_127_0_0_1_20128_API_KEY` and `HERMES_CUSTOM_LOCALHOST_20128_API_KEY`)
- 9router state dir `/root/.9router/` (sqlite db, model catalog, jwt-secret, cloudflared tunnel)

## How to Run

All checks/commands run through the `terminal` tool. Never stop the service without a same-command recovery path.

## Quick Reference

- Health: `curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:20128/v1/models` (expect 200)
- Status: `systemctl is-active 9router && systemctl show 9router -p NRestarts`
- Logs: `journalctl -u 9router -n 40 --no-pager`
- Port: `ss -tlnp | grep 20128` (expect `next-server` process)
- CLI help: `9router --help` (flags: `-p/--port`, `-H/--host`, `-n/--no-browser`, `-l/--log`, `-t/--tray`, `--skip-update`; subcommand `9router xai video`)
- Model list JSON: `curl -s http://127.0.0.1:20128/v1/models`
- Switch model: `hermes config set model.default <name>` then restart the gateway/session
- Public UI: `https://9router.free-account.my.id/login`

## Procedure

1. **Health check (always first):**
   ```bash
   systemctl is-active 9router
   ss -tlnp | grep 20128
   curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:20128/v1/models
   ```
   All three must pass (active / listening / 200) before touching anything else.

2. **Switch the model Hermes uses (e.g. ApikeyFree → Hermes):**
   Both `Hermes` and `ApikeyFree` are 9router **combos** (`"owned_by":"combo"` in `/v1/models`), not single models — a combo fans out to ~14 upstream models with round-robin + sticky strategy (visible in logs: `Combo "Hermes" with 14 models (strategy: round-robin, sticky: 1)`).
   ```bash
   hermes config set model.default Hermes
   ```
   Do NOT hand-edit `config.yaml` for this — `hermes config set` avoids indent corruption. The active provider block stays: `model.provider: custom`, `base_url: http://127.0.0.1:20128/v1`.

3. **Register newly discovered 9router models into Hermes** (only when a model is missing):
   The `custom_providers` entry `name: 9router` in `~/.hermes/config.yaml` lists models under `models:` (e.g. `Hermes: {}`, `ApikeyFree: {}`, `deepseek-v4-flash/glm-5.3`, `nvidia/nemotron-3-ultra-550b-a55b`, `gemini/gemini-3.1-pro-preview`). Re-run model discovery or add the entry, then the model is selectable as `model.default`.

4. **Verify which upstream actually served a request:**
   ```bash
   journalctl -u 9router -n 20 --no-pager
   ```
   Look for `[CHAT] Combo ...`, `[COMBO] Trying model N/14: <id>`, `▶ POST Hermes → <account>/<model>`, and `DONE <ms> · TTFT <ms> · IN <tok> · OUT <tok>` lines.

5. **Restart 9router (atomic, self-recovering):**
   Combine stop/start/port-wait/health in ONE `terminal` command, e.g.:
   ```bash
   systemctl restart 9router && for i in $(seq 1 30); do curl -s -o /dev/null --max-time 2 http://127.0.0.1:20128/v1/models && break; sleep 1; done; curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:20128/v1/models
   ```
   Only return to the user after the final curl prints 200. For a full manual→systemd swap (kill manual process, wait for port free, start unit, fallback), the ready-made script `/root/9router-swap.sh` exists — run it detached, its log is `/var/log/9router-swap.log`.

## Pitfalls

- **Restarting 9router severs the assistant's own model link.** Expect the current turn to fail or stall; the atomic command pattern above minimizes the window. Never schedule unattended restarts without recovery.
- **Missing `--tray --skip-update` flags = restart loop.** Without them `cli.js` opens the TUI menu, gets EOF on empty systemd stdin, exits, and `Restart=always` loops it (NRestarts climbs). The unit file already carries both flags — do not "simplify" them away.
- **Two API-key env vars exist for the same gateway** (`HERMES_CUSTOM_127_0_0_1_20128_API_KEY` for the active `model:` block, `HERMES_CUSTOM_LOCALHOST_20128_API_KEY` for the `custom_providers` 9router entry using `http://localhost:20128/v1`). Don't delete one assuming it's a duplicate.
- **`next-server` is the listener process name**, not `node`/`9router` — grep `ss` output accordingly.
- NRestarts > 0 on its own is not an incident (transient restarts happen); check `ActiveEnterTimestamp` and health endpoint instead.
- Model names with a slash (e.g. `deepseek-v4-flash/glm-5.3`) are valid IDs — quote them in shell commands.

## Verification

```bash
systemctl is-active 9router && curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:20128/v1/models
```
Expected output: `active` then `200`.
