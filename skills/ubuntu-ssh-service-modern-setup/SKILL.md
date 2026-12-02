---
name: "ubuntu-ssh-service-modern-setup"
description: "Deploy SSH/Dropbear multi-port on Ubuntu 22.04+/24.04."
tags: [ssh, dropbear, ubuntu-24.04, systemd, deployment, vpn]
---

# Ubuntu 22.04+ SSH/Dropbear Multi-Port Deployment

Use when setting up OpenSSH or Dropbear to listen on custom ports (e.g., 22, 200, 40000, 51443, 58080) on Ubuntu 22.04, 22.10, or 24.04 LTS. Modern Ubuntu uses systemd socket activation which silently conflicts with custom `sshd_config` ports.

## Core Problem
Ubuntu 22.10+ deprecates traditional SSH startup; `ssh.socket` (systemd socket activation) now intercepts all SSH traffic and ignores `sshd_config` Port directives for non-standard ports. This breaks proxied SSH setups (HAProxy, nginx) and multi-port SSH listeners unless explicitly disabled.

## Procedure

### 1. Disable SSH Socket Activation (Critical)

```bash
systemctl disable --now ssh.socket 2>/dev/null || true
systemctl enable --now ssh.service 2>/dev/null || true
```

**Why:** The `ssh.socket` unit binds port 22, passes connections to sshd, and **ignores all Port directives in sshd_config**. Without disabling it, HAProxy/nginx backends and port 40000, 58080, etc. are unreachable from sshd. Verify: `systemctl is-active ssh.socket` must return "inactive".

### 2. Add Custom Ports to `sshd_config`

```bash
sed -i '/Port 22/a Port 200' /etc/ssh/sshd_config
sed -i '/Port 22/a Port 40000' /etc/ssh/sshd_config
sed -i '/Port 22/a Port 51443' /etc/ssh/sshd_config
sed -i '/Port 22/a Port 58080' /etc/ssh/sshd_config
```

Each port on its own line after `Port 22`.

### 3. Restart SSH Service

```bash
systemctl restart ssh 2>/dev/null || systemctl restart sshd 2>/dev/null || /etc/init.d/ssh restart 2>/dev/null
```

Use the fallback chain: modern systemd → legacy name → init.d (for maximum compatibility across Ubuntu versions).

### 4. Install and Enable Dropbear (if needed)

Dropbear listens on separate ports (typically 109, 143) and is often used alongside OpenSSH in multi-protocol setups.

```bash
apt -y install dropbear
dropbearkey -t dss -f /etc/dropbear/dropbear_dss_host_key
chmod 600 /etc/dropbear/dropbear_dss_host_key
echo "/bin/false" >> /etc/shells
echo "/usr/sbin/nologin" >> /etc/shells
systemctl enable dropbear 2>/dev/null || true
systemctl restart dropbear 2>/dev/null || /etc/init.d/dropbear restart 2>/dev/null || true
```

Use `systemctl enable` even though the restart line includes fallback to init.d; systemd integration is preferred.

### 5. Verify Status with `systemctl is-active` (not `status`)

```bash
systemctl is-active ssh      # Output: "active" or "inactive"
systemctl is-active dropbear # Output: "active" or "inactive"
```

In scripts, always use `systemctl is-active SERVICE` (clean output: active/inactive, exit 0/3) instead of parsing `systemctl status` output (varies: "running", "exited", etc. across versions).

When checking status in conditional scripts, test for **both** "active" **and** "running" to handle older and newer systemd output:
```bash
if [[ $ssh_service == "active" ]] || [[ $ssh_service == "running" ]]; then
   status_ssh="ON"
else
   status_ssh="OFF"
fi
```

## Pitfalls

**Pitfall: Custom SSH ports silently ignored on Ubuntu 22.10+/24.04**
- Root cause: `ssh.socket` systemd unit intercepts port 22 and passes to sshd, ignoring sshd_config Port entries for other ports.
- Check: `systemctl is-active ssh.socket` should be "inactive". If "active", socket activation is overriding your config.
- Fix: Run step 1 (disable socket, enable service). Restart sshd. Test connectivity to alternate port: `ssh -p 58080 user@host`.

**Pitfall: php package pulls apache2 dependency (port 80 conflict with nginx)**
- When installing `php php-fpm`, apt may pull in `apache2` which binds port 80, conflicting with nginx.
- Solution: Install `php-fpm php-cli` (not `php` alone), and aggressively stop/disable/remove apache2:
  ```bash
  systemctl stop apache2 2>/dev/null || true
  systemctl disable apache2 2>/dev/null || true
  apt-get remove --purge -y apache2* 2>/dev/null || true
  ```
- Place this **after** the php installation line to catch any apache2 that snuck in.

**Pitfall: Dropbear service checks fail on systemd-based Ubuntu**
- `/etc/init.d/dropbear status` does not parse cleanly on modern systems. Direct output to avoid script errors.
- Use: `systemctl is-active dropbear 2>/dev/null || echo "inactive"` with error suppression.

**Pitfall: HAProxy backend error `backend X has no server available`**
- HAProxy tries to reach SSH on a custom port, but sshd is not listening there.
- Verify:
  1. `ss -tlnp | grep sshd` — does sshd listen on the HAProxy backend port? If not, socket activation is still interfering or ports were not added to sshd_config.
  2. `systemctl is-active ssh` — is SSH service running? If not, restart it.
  3. Check HAProxy config backend port vs sshd_config Port directives — must match exactly.

**Pitfall: `chmod` fails with "Operation not permitted" on system files**
- Files like `/root/.profile` may have the immutable flag set (e.g., by a prior script).
- Solution: Remove immutable flag before chmod:
  ```bash
  chattr -i /root/.profile 2>/dev/null || true
  chmod 644 /root/.profile 2>/dev/null || true
  ```
- Use `2>/dev/null || true` to allow non-zero exit if the file has no immutable flag.

## Common Backend Ports

When proxying via HAProxy or nginx:
- **OpenSSH:** Standard 22, then proxy alternate ports (40000, 51443, 58080) via load balancer; sshd listens on all via sshd_config.
- **Dropbear:** Typically 109 (POP3 tunnel), 143 (IMAP tunnel) — alternative to OpenSSH or complementary for multi-protocol setups.
- **WebSocket SSH:** A separate service (`ws.service`) that tunnels SSH over WebSocket; check `systemctl is-active ws` for dashboard status.

## Service Check Pattern for Dashboards

If building a status dashboard (e.g., menu scripts), always use:
```bash
service_status=$(systemctl is-active SERVICE_NAME 2>/dev/null || echo "inactive")
if [[ $service_status == "active" ]] || [[ $service_status == "running" ]]; then
   display="ON"
else
   display="OFF"
fi
```

This handles both old `systemctl status` output ("running") and new `systemctl is-active` output ("active"), and gracefully defaults to "inactive" if the service does not exist.

## References

- [references/dropbear-config.md](references/dropbear-config.md) — Dropbear port selection and integration.
- [references/haproxy-ssh-backend.md](references/haproxy-ssh-backend.md) — HAProxy backend mapping and health checks.