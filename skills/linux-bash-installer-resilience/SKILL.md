---
name: linux-bash-installer-resilience
description: Use when writing or fixing Linux bash VPS installers.
---

# Linux Bash Installer and Updater Resilience

Follow this pattern whenever writing, auditing, or repairing Debian/Ubuntu bash provisioning scripts, modular sub-installers, and self-updaters so transient APT locks, slow mirrors, or upstream TLS resets never leave half-installed services.

## Procedure

### 1. Wrap every `apt-get` call in a lock-aware retry helper

Define `apt_with_retry()` at the top of both the main installer and every sub-installer or updater that installs packages:

```bash
apt_with_retry() {
    local max_attempts=3
    local attempt=1
    while [ "$attempt" -le "$max_attempts" ]; do
        if DEBIAN_FRONTEND=noninteractive apt-get \
            -o DPkg::Lock::Timeout=120 \
            -o Acquire::Retries=5 \
            -o Acquire::http::Timeout=30 \
            -o Acquire::https::Timeout=30 \
            "$@"; then
            return 0
        fi
        DEBIAN_FRONTEND=noninteractive dpkg --configure -a >/dev/null 2>&1 || true
        DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=120 update -y >/dev/null 2>&1 || true
        attempt=$((attempt + 1))
        sleep 2
    done
    return 1
}
```

- **Never assume `apt-get` shares `apt`'s lock wait.** On Ubuntu 20.04+, `/etc/apt/apt.conf.d` sets `binary::apt::DPkg::Lock::Timeout "120"` only for the interactive `apt` CLI while `apt-get` defaults to `0`, so an `apt-get` call right after `apt upgrade` fails in milliseconds when `PackageKit` (`DPkg::Post-Invoke`), `apt-daily`, or `unattended-upgrades` holds `/var/lib/dpkg/lock-frontend`.
- **Guard package removal loops individually.** When purging conflicting services (e.g., `nginx*`, `ufw*`, `apache2*`), iterate one glob per `apt-get -o DPkg::Lock::Timeout=120 remove --purge "$glob" -y || true` so an absent package glob never triggers unnecessary retries or aborts removal of later packages.

### 2. Isolate critical daemon packages from optional bloat

Split package installation into ordered tiers rather than one 50-package `apt-get --reinstall --fix-missing install` transaction:

1. **Core runtime packages first**: install small, essential daemons and utilities together (`dropbear`, `fail2ban`, `python3-systemd`, `jq`, `curl`, `wget`, `unzip`, `zip`, `socat`, `cron`, `iptables-persistent`, `chrony`).
2. **Build toolchain second**: install compilers (`build-essential`, `libsqlite3-dev`, `make`) before scripts that compile from source.
3. **Optional/cosmetic tools last with `--no-install-recommends`**: install utilities like `neofetch`, `screenfetch`, `nmap`, or `ruby` with `--no-install-recommends ... || true`. Package managers otherwise pull tens of megabytes of transitive Recommends (such as `chafa` -> `imagemagick` -> `libgs9`/Ghostscript), causing one slow mirror transfer to abort the entire batch and leave core daemons uninstalled.
4. **Verify critical packages explicitly**: check `dpkg -s <pkg>` for every required service right after installation; retry individually on failure and `exit 1` with a clear error rather than continuing.

### 3. Download files atomically through a temp sibling (`download_with_retry`)

Never pass the live destination path directly to `wget -q -O "$dest"` or unguarded `curl -o "$dest"`:

```bash
download_with_retry() {
    local url="$1" dest="$2" max_attempts="${3:-5}" delay="${4:-2}"
    local tmp_file attempt=1
    mkdir -p "$(dirname "$dest")"
    tmp_file=$(mktemp "${dest}.tmp.XXXXXX") || return 1
    while [ "$attempt" -le "$max_attempts" ]; do
        rm -f "$tmp_file"
        if command -v wget >/dev/null 2>&1 && wget -q --timeout=20 --tries=1 -O "$tmp_file" "$url" && [ -s "$tmp_file" ]; then
            mv -f "$tmp_file" "$dest"
            return 0
        fi
        rm -f "$tmp_file"
        if command -v curl >/dev/null 2>&1 && curl -fsSL --connect-timeout 15 --max-time 120 -o "$tmp_file" "$url" && [ -s "$tmp_file" ]; then
            mv -f "$tmp_file" "$dest"
            return 0
        fi
        rm -f "$tmp_file"
        [ "$attempt" -lt "$max_attempts" ] && sleep "$delay"
        attempt=$((attempt + 1))
    done
    return 1
}
```

- **Avoid zero-byte truncation on TLS resets.** `wget -O "$dest"` opens and truncates `$dest` before completing the TLS handshake, wiping live scripts/configs or creating `0`-byte binaries when upstream CDN/Anycast routes emit `TCP RST` (`wget` exit 4 / `curl` exit 35).
- **Do not rely on `--retry-all-errors` for Ubuntu 20.04 compatibility.** `curl 7.68.0` on focal lacks `--retry-all-errors` and rejects the flag; explicit retry loops with `wget` + `curl -fsSL` work across Ubuntu 20.04–24.04 and Debian 10–12.
- **Check `-s` (non-empty) and archive integrity before use.** Replace `[ -f "$cached" ]` checks with `[ -s "$cached" ]` so an interrupted prior download is never copied as valid, validate archives (`unzip -tq` / `tar -tzf`) inside the retry loop, validate fetched scripts (`bash -n` / `python3 -m py_compile`) before `mv`, and skip known-404 legacy URLs.

### 4. Make sub-installers and updaters self-healing

- **Never rely on the parent script having installed a daemon's package.** Sub-installers and `update` scripts must verify `dpkg -s <pkg>` / `command -v <bin>` and install missing dependencies with `apt_with_retry` before writing configs or restarting services.
- **Do not gate setup behind `if [ -d /etc/<service> ]`.** Guarding configuration with directory existence silently skips configuring critical tools like Fail2Ban whenever the initial install missed that package, leaving subsequent updates unable to repair the host.
- **Unmask and support both systemd and SysV init.** Run `systemctl unmask <svc> >/dev/null 2>&1 || true` before `enable`/`restart`, fall back cleanly between `systemctl restart <svc>` and `/etc/init.d/<svc> restart` in control menus, and provide an `apt` fallback if source compilation fails due to missing compilers.

### 5. Preserve failures and diagnose silent skips accurately

- **Avoid blind `>/dev/null 2>&1` + `clear` masking failures.** Suppressing command stderr and immediately clearing the scrollback buffer hides `Could not get lock` or `make: command not found` errors while printing misleading `[ ok ]` banners; fail fast on required components and log non-zero exits.
- **Triage suspected network/APT skips with filesystem mtimes and `syslog`.** When an installer finishes without expected packages, compare `/var/lib/dpkg/info/*.list`, target config timestamps, `apt-config dump | grep -i Lock`, and `PackageKit` activation lines in `/var/log/syslog` to distinguish lock failures from mirror timeouts; isolate upstream path MTU/TLS resets with `tcpdump` (comparing `SYN-ACK` vs `RST` IP TTLs) and `ping -M do` against `1.1.1.1` rather than `8.8.8.8` (which drops ICMP Echo payloads >1420 bytes by policy).
