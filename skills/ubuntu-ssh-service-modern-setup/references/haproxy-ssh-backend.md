# HAProxy Backend Configuration for SSH/Dropbear Proxying

When proxying SSH or Dropbear through HAProxy, backends must point to the correct localhost ports where each service listens.

## OpenSSH Backend (Port 58080)

```
backend ssh_backend
  balance roundrobin
  server ssh_server 127.0.0.1:58080 check
```

- **58080:** OpenSSH custom port (must match a Port directive in `/etc/ssh/sshd_config`).
- `check`: HAProxy probes the backend to confirm it is available; if down, traffic is not routed.
- If HAProxy logs show `backend ssh_backend has no server available`, SSH is not listening on 58080.

## Dropbear Backend (Port 109 or 143)

```
backend dropbear_backend
  balance roundrobin
  server dropbear_server 127.0.0.1:109 check
```

- **109:** POP3 tunnel port (Dropbear primary).
- **143:** IMAP tunnel port (Dropbear alternative; use if 109 is in use elsewhere).
- Must match the Dropbear port in `/etc/default/dropbear`.

## Troubleshooting: Backend Unavailable

If HAProxy logs show `backend X has no server available`:

1. **Verify the service is running:**
   ```bash
   systemctl is-active ssh      # Should be: active
   systemctl is-active dropbear # Should be: active
   ```

2. **Verify the service is listening on the correct port:**
   ```bash
   ss -tlnp | grep -E 'sshd.*58080|dropbear.*109'
   ```
   Output should show `LISTEN` with the service and port. If blank, the service is not listening.

3. **Check HAProxy config port vs service port:**
   - HAProxy backend `ssh_backend` says 58080.
   - `/etc/ssh/sshd_config` must have `Port 58080`.
   - `ss -tlnp | grep sshd` must show 58080 in the LISTEN line.
   - All three must match exactly.

4. **Check for ssh.socket interference (Ubuntu 22.10+/24.04):**
   ```bash
   systemctl is-active ssh.socket
   ```
   If this returns `active`, socket activation is preventing sshd from listening on custom ports. Disable it:
   ```bash
   systemctl disable --now ssh.socket
   systemctl enable ssh.service
   systemctl restart ssh
   ```
   After disabling socket, re-check that sshd is listening on 58080.

## HAProxy Frontend (example)

Frontend rules typically forward based on port or SNI:

```
frontend incoming
  bind *:58080
  default_backend ssh_backend
```

This routes all traffic on external port 58080 to the `ssh_backend`, which then proxies to 127.0.0.1:58080 (local sshd listener).