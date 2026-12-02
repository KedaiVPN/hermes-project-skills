# Rainbow vs Dynamic Repository Structural Comparison

Key architectural and workflow differences between KedaiVPN/rainbow and KedaiVPN/dynamic installers. Both target the same VPN stack (HAProxy + Nginx + Xray + Dropbear/SSH) but use different layouts and sequencing.

## Repository Structure

### Rainbow
- **Layout**: Modular installer scripts in `install/`, menu/bot in encrypted ZIPs
- **HAProxy config**: Standalone file `install/haproxy.cfg` downloaded during install
- **Menu**: `menu/menu.zip` (1.1 MB, encrypted with `$pwadm`), installed via `res7()` function
- **Bot**: `bot/bot.zip` (85 KB), `bot/kyt.zip` (974 KB) containing Telegram bot automation
- **WebSocket proxy**: `sshws/insshws.sh` + `sshws/ws` binary for SSH-over-WebSocket

### Dynamic
- **Layout**: Flat root scripts, no encrypted archives
- **HAProxy config**: Inline heredoc in `ins-xray.sh` lines 184-267
- **Menu**: Standalone scripts in root (`menu4.sh`, `menu-ssh.sh`, `menu-vmess.sh`, etc.)
- **Bot**: None
- **WebSocket proxy**: `ws-stunnel` Python script for OpenVPN-over-WebSocket (line 134-160)
- **API backend**: Node.js REST API (`api/server.js`) with `api-modules/` for SSH/Xray CRUD

## Installation Flow Comparison

### Rainbow `setup.sh`
```
1. License check (izintxt API, grep/awk parsing)
2. DNS lock (chattr +i /etc/resolv.conf)
3. pointing.sh
4. ssh-vpn.sh         → stops haproxy/nginx for cert, does NOT restart
5. ins-xray.sh        → restarts haproxy/nginx/xray
6. insshws.sh         → installs ws binary + config
7. set-br.sh
8. res7() → menu/update.sh → downloads encrypted menu.zip
9. slowdns/installsl.sh
10. udp-custom.sh
```

### Dynamic `setup.sh`
```
1. License check (tunneling JSON API, structured response)
2. Domain input prompt
3. HAProxy config written inline (no separate file)
4. Certificate generation (certbot, embedded in setup.sh)
5. vnstat.sh
6. ssh-vpn.sh         → does NOT stop haproxy (different flow)
7. udp-custom.sh
8. ins-xray.sh        → writes HAProxy config, generates xray.pem, restarts services
9. set-br.sh
10. Menu scripts downloaded individually to /usr/bin/
11. Cron setup (cek-lisensi every 3 min, auto-delete/cleaner)
```

## Key Behavioral Differences

### Service Restart Sequencing
- **Rainbow**: `ssh-vpn.sh` stops haproxy/nginx (line 112-113), later script restarts them. Intermediate "service down" state is expected.
- **Dynamic**: `ins-xray.sh` generates cert and immediately restarts services in same script. No intermediate down state.

### HAProxy Backend Port
- **Rainbow** (before fix): `dropbear_backend` pointed to `127.0.0.1:58080` (incorrect)
- **Rainbow** (after fix): `dropbear_backend` points to `127.0.0.1:143` (correct)
- **Dynamic**: `dropbear_backend` points to `127.0.0.1:58080` (same initial error as rainbow)
- **Both**: Dropbear actually listens on `143` (DROPBEAR_PORT) and `109` (DROPBEAR_EXTRA_ARGS -p 109)

### DNS Resolver Locking
- **Rainbow**: Explicitly locks `/etc/resolv.conf` immutable with `chattr +i` after writing `8.8.8.8` and `1.1.1.1` (setup.sh line 9)
- **Dynamic**: Does NOT lock resolver; relies on distro/cloud-init DNS

### License Verification
- **Rainbow**: Plaintext `grep | awk` parsing of `izintxt` endpoint response
- **Dynamic**: Structured JSON parsing of `tunneling?ip=` endpoint with validation

### Bot Backup/Restore System
- **Rainbow**: `bot-restore` wholesale overwrites `/etc/passwd`, `/etc/shadow`, `/etc/group`, `/etc/gshadow` from backup archive, reintroducing deleted users and reverting password changes
- **Dynamic**: No bot system; no automatic account-database restoration

### Cron Jobs
- **Rainbow**: None in main installer; added later by menu scripts if `res7()` runs
- **Dynamic**: Immediate cron setup in `setup.sh` line 385-417:
  - `*/3 * * * * /usr/local/bin/cek-lisensi` (license recheck every 3 min)
  - Daily cleanup tasks (`delete`, `cleaner`, `xp`, `clearlog`)

### SSH Password Authentication
- **Rainbow**: Explicitly fixes `PasswordAuthentication yes` in `ssh-vpn.sh` line 155
- **Dynamic**: Comments `AcceptEnv` but does NOT explicitly set `PasswordAuthentication yes`

## Destructive Operations Comparison

### Rainbow
- No `rm -rf` of system directories in license failure path (cleaned in prior commits)
- DNS lock is additive (writes + immutable), not destructive

### Dynamic `setup.sh` lines 82-89
```bash
rm -fr /usr/local/bin/xray
rm -fr /usr/local/bin/stunnel
rm -fr /usr/local/bin/stunnel4
rm -fr /etc/nginx
rm -fr /var/lib/scrz-prem/
rm -fr /usr/bin/xray
rm -fr /etc/xray
rm -fr /usr/local/etc/xray
```
Deletes entire Xray and Nginx directories before reinstall. Risky if user configs exist.

## Recurring "newbie" User Root Cause

**Rainbow only**: `bot/bot.zip` → `bot-restore` script copies `/root/backup/passwd` to `/etc/passwd` and `/root/backup/shadow` to `/etc/shadow` when restore is triggered (manually or via Telegram bot). Any user in the backup (including `newbie`) reappears on the live system.

**Dynamic**: No bot system, no account-database restore mechanism.

## Recommendations

- **Rainbow**: Remove or replace wholesale `/etc/passwd` restoration in `bot-restore` with VPN-database-only backup.
- **Dynamic**: Add explicit `PasswordAuthentication yes` fix to `ssh-vpn.sh` to prevent lockouts.
- **Both**: Fix HAProxy backend port to match actual Dropbear listen port (143).
