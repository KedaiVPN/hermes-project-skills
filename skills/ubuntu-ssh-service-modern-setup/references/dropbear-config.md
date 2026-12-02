# Dropbear Configuration Reference

Typical `/etc/default/dropbear` for multi-port SSH setups:

```bash
# Dropbear port configuration
DROPBEAR_PORT=143
DROPBEAR_EXTRA_ARGS="-b /etc/issue.net -p 109"
```

## Port Meanings
- **143:** IMAP tunnel port — common filter-friendly port used by many ISPs and corporate proxies.
- **109:** POP3 tunnel port — alternative second port for redundancy or multi-service setups.
- `-b /etc/issue.net`: Banner file displayed on connection.
- `-p PORT`: Additional port to listen on (e.g., `-p 109 -p 143` for multiple ports in a single line).

## Integration with OpenSSH
In a typical VPN/proxy setup:
- **OpenSSH (sshd)** listens on: 22, 200, 40000, 51443, 58080 (configured in `/etc/ssh/sshd_config` via Port directives).
- **Dropbear** listens on: 109, 143 (configured in `/etc/default/dropbear`).
- **HAProxy** backend maps custom ports to service listeners:
  - Backend `ssh_backend` → 127.0.0.1:58080 (OpenSSH).
  - Backend `dropbear_backend` → 127.0.0.1:109 or 143 (Dropbear).

## Verification

After updating `/etc/default/dropbear`, restart and verify:
```bash
systemctl restart dropbear
ss -tlnp | grep dropbear  # Confirm listening ports
```