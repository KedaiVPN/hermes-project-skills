# SlowDNS / DNSTT implementation notes

## Reference architecture

Treat the client and server protocol as a matched pair. Legacy DNSTT/SLDNS commonly uses a TXT-oriented server, while the official HTTP Custom package used by the target HC build uses its own packaged `slowdns` binary and must not be replaced with a generic DNSTT server merely because dependency lineage overlaps.

For the official HTTP Custom package:

```text
HTTP Custom
  -> configured resolver or direct VPS:53
  -> delegated SlowDNS zone
  -> official slowdns server
  -> TCP 127.0.0.1:22
  -> OpenSSH
```

The server command shape is:

```bash
dnstt-server -udp :5300 \
  -privkey-file /etc/slowdns/server.key \
  ns-example.example.com \
  127.0.0.1:22
```

Expose UDP 53 with an idempotent redirect to 5300 when the port is free. Do not bind or redirect blindly: existing DNS services and firewall rules must be checked first.

## DNS delegation contract

A derived display value such as `ns-depa2.example.com` is not itself a DNS record. The operator must create delegation records at the DNS provider. A typical layout is:

Do not collapse the display convention, authoritative host, and tunnel zone into one assumption. Verify the exact FQDNs with `dig +trace`, `dig A`, and `dig NS`; a nested Cloudflare zone or an NS record created at the wrong zone can produce a valid-looking account that recursive resolvers cannot route.

The VPS/server hostname and the delegated SlowDNS name are separate values, and HTTP Custom may require both fields simultaneously: the server/IP field identifies the VPS endpoint while the SlowDNS field identifies the delegated tunnel zone. Do not substitute the VPS hostname for the NS field merely because the NS name has no standalone A record. The DNS resolver field is a transport choice, not the same thing as `Ns-Domain`: a direct `VPS_IP:53` value sends queries straight to the tunnel server, while `1.1.1.1:53` depends on public delegation. Both are legitimate only when the corresponding path is tested.

```text
A   authoritative-host.example.com  -> VPS IPv4
NS  tunnel-zone.example.com         -> authoritative-host.example.com
```

If the product convention is `ns-<vps-domain>`, use that exact string in the account output and service zone, but explain that Cloudflare still needs the corresponding A/NS records. Do not add a DNS provider token or pretend the record was created when the feature only computed the name.

## State and output contract

When debugging missing account fields, read the live state and the actual generated artifact before editing: verify `systemctl is-active`, the state file and key format, the installed helper/generator under `/usr/bin` or `/usr/lib`, then the account file and its mtime. Keep terminal/log output and the public account file as separate output paths; update both when the product promises both.

Use the directory documented by the selected package. For the official HTTP Custom package:

```text
/root/slowdns/server.key   # private; mode 600
/root/slowdns/server.pub   # public; mode 644
/root/slowdns/slowdns.env  # validated manager state; mode 600
```

For a legacy DNSTT installation, preserve its old state long enough to migrate and roll back; do not mix old `/etc/slowdns` paths into the new unit after migration.

The public key must validate as exactly 64 hexadecimal characters before being emitted. Account producers should call one shared helper:

- terminal SSH output: print `DNS: <vps-domain-or-ip>:53`, `Domain`, `Ns-Domain`, and `Pubkey` only when `systemctl is-active slowdns.service` succeeds; derive `DNS` from the VPS endpoint rather than a public recursive resolver stored in manager state;
- API SSH output: append `dns`, `domain`, `ns_domain`, and `pubkey` only in the active state, with `dns` set to `<vps-domain-or-ip>:53`;
- disabled state: preserve the old output contract, not `null`, empty fake values, or a new mandatory schema.

## HTTP Custom compatibility diagnosis

Use this evidence order before changing the implementation:

1. Run a successful native client against the same VPS IP, tunnel zone, key, resolver, and SSH target; record the exact client/core and binary hash.
2. Run the failing HTTP Custom profile with a timestamp and capture `journalctl -u slowdns.service` for that interval; do not rely on the app's generic `SocketException` alone.
3. Classify the server result: no query means network/firewall/path failure; `not authoritative` means zone/delegation mismatch; `QTYPE != TXT` or `FORMERR` means client capability/query-shape mismatch; base32 errors mean the query reached DNSTT but the encoded label is not the protocol this server expects; a session/stream means DNS transport passed and SSH/authentication is the next layer.
4. Compare the failing client's query type, encoded labels, EDNS behavior, and domain suffix with the native client's wire behavior. Public-key length alone cannot establish protocol compatibility.
5. Test direct VPS DNS and recursive DNS separately. A successful direct test does not validate public delegation; a successful native recursive test does not validate the app's resolver implementation.
6. Only after a real HTTP Custom handshake succeeds should account output defaults, DNS mode recommendations, or a server-core replacement be published.

Never replace a working server core merely because one app fails: first prove whether the app uses upstream DNSTT, a fork, or a different SlowDNS protocol. A real packet capture is the decision point: TXT-only queries indicate DNSTT/SLDNS compatibility testing; a probe cycling through NULL/CNAME/NS/SRV/MX/TXT indicates an iodine-style or custom multi-QTYPE protocol. Do not infer compatibility from a 64-hex public key, a repository name, a native client session, or an installer claiming to support HTTP Custom. Reject closed, stripped installer binaries that execute hidden shell scripts or mutate the host before their wire behavior and side effects are auditable; use an isolated sandbox or a source-available implementation instead.

## Live custom-core audit recipe

Use this recipe when a third-party server works with HTTP Custom but Dynamic does not:

1. Connect read-only and record the host key in a dedicated scratch file; do not bypass a changed host key silently.
2. Collect `cat /etc/os-release`, `uname -a`, `systemctl cat <service>`, `systemctl show <service> -p ExecStart -p MainPID`, `ps`, `ss -lntup`, `iptables -t nat -S`, `iptables -S`, forwarding sysctls, and `journalctl -u <service>`.
3. Hash the live core and compare it against every repository/user-supplied candidate before treating it as the same implementation. Copy the binary to scratch; inspect `file`, ELF headers, packer markers, Go build info, strings, and package/source-path symbols.
4. For UPX-packed Go binaries, unpack only the scratch copy. Record both hashes and inspect dependency markers; do not execute `-h`, `--version`, `-gen-key`, or the unpacked output.
5. Classify the transport stack: DNS encoding/records, Noise, KCP, smux, FEC, and TCP upstream. Treat logs such as per-mode effective MTU as evidence of multiple transport encodings, not as proof of a particular QTYPE mapping.
6. Correlate a successful client attempt with journal session/stream events and the upstream TCP connection. Capture the working server's UDP/53 traffic in a synchronized attempt; use the PCAP to map QTYPE, QNAME framing, EDNS, response RDATA, and mode selection.
7. Build an offline fixture before implementing: parse Ethernet/IPv4/UDP/DNS into CSV/JSON, record the PCAP hash, and run synthetic parser tests for compressed DNS names, VLAN frames, QTYPE `NULL`, and malformed packets. For Base32 QNAMEs, decode only the labels before the exact zone suffix and preserve byte offsets as observations; do not name fields as session/direction/sequence until a time-ordered correlation supports that meaning.
8. Pair data-bearing responses conservatively using QNAME, QTYPE, source/client context, timestamp, and queue order. Treat DNS transaction ID alone as insufficient, and report ambiguous or unmatched packets instead of forcing a match. Compare at least two complete app attempts and stop capturing when the invariant is proven.
9. Compare the working server and Dynamic in a decision list: core hash, command arguments, domain/delegation, public key format, UDP 53 path, internal port, NAT ordering, firewall backend, forwarding, OS/kernel, and upstream SSH. Do not alter the working server or Dynamic during this phase.
8. Remove temporary audit access and verify the key is absent before reporting results.

Do not publish a source implementation or migrate production from dependency strings and logs alone. The wire capture and a side-by-side lab probe are the acceptance evidence for HTTP Custom compatibility.

## Official HTTP Custom SlowDNS package migration recipe

Use this when an official vendor archive is available and the target app/client version is known:

1. Treat the archive as untrusted data. Record `file`, archive SHA-256, tar listing, extracted file types, per-file hashes, and README/installer contents without running the installer or binaries.
2. Hash-match the packaged server binary against the working reference before assuming a new protocol core was found. If hashes match, stop reverse-engineering the dependency names and compare deployment contract instead.
3. Read the package documentation for the required directory, direct listener, domain, upstream, key locations, and network hooks. Stage the package binary/unit/helper on the target, but do not replace the live service until a rollback directory contains the old unit, binary, keys, state, and firewall/NAT snapshot.
4. Preserve the existing SlowDNS keypair unless the client profile is intentionally being changed. Keep the operator SSH public key untouched and verify its exact line after the migration.
5. If the package requires direct UDP 53, bind to the public VPS address when a loopback resolver already owns `127.0.0.53:53`; do not rely on a redirect to an internal port unless the package explicitly documents that topology.
6. Audit NAT before starting the service. If another service redirects all UDP ports to its own port, replace that one rule with equivalent ranges excluding UDP 53; do not stop the other service or flush unrelated firewall rules.
7. Generate the systemd unit with concrete arguments. Do not leave optional shell placeholders such as `${EXTRA_ARGS}` in `ExecStart`; systemd passes them literally when empty. Run `daemon-reload`, start the unit, and inspect `systemctl show -p ExecStart`.
8. Verify the migration in layers: service active/enabled, process argv, public UDP 53 listener, no SlowDNS redirect, expected NOTRACK/network hooks, package hash, domain resolution, key length, operator-key persistence, and finally an actual client attempt correlated with journal session/stream and upstream SSH evidence. Keep the timestamped rollback until the client test passes.

## Repository lifecycle wiring

When the repository manages the server lifecycle, use one manager for both fresh install and update:

1. Bundle or fetch the exact official package from a stable source and pin both archive and binary SHA-256 values. Reject a changed checksum rather than replacing a working core.
2. Make fresh install call the same idempotent `enable`/migration function used by `update.sh`; do not maintain separate install and update implementations.
3. On legacy servers, migrate the old keypair into the official package layout before starting the new unit; never silently regenerate the public key during an update.
4. Update menu dispatch, terminal/API account fields, and factory reset together. Account output must show both server domain and NS domain when active.
5. Preserve unrelated UDP services by excluding only UDP/53 from a broad UDP Custom NAT rule; verify both services after update.
6. Run shell syntax checks, focused SlowDNS tests, and the complete repository test tree before committing. Verify the remote branch and PR state from GitHub after pushing; do not claim CI passed when no checks are reported.

## Verification sequence

1. Validate the shell scripts with `bash -n`.
2. Download the architecture-specific DNSTT binary and compare `sha256sum` with the official `SHA256SUMS` entry.
3. Generate a temporary keypair with `-gen-key`; assert private and public key lengths are 64 hex characters. Never use the temporary private key in production.
4. Check that the service unit targets `127.0.0.1:22`, not an Xray port or a public address.
5. Check that activation rejects occupied UDP 53/5300 and that enable/disable rules are idempotent.
6. Generate active and inactive API fixtures and run `python3 -m json.tool` over both responses.
7. Run all `tests/test_*.sh`, `git diff --check`, and a changed-file scan proving no Nginx/Xray/HAProxy config was modified.
8. Only after repository verification, deploy or activate on a VPS and test DNS delegation plus an actual HTTP Custom connection.

## Security boundaries

- Never commit `server.key`, API tokens, Cloudflare credentials, or live account passwords.
- Never download a private key from a repository or reuse a shared public key across servers.
- On disable, stop only the SlowDNS service and remove only its own UDP rules; preserve SSH, Dropbear, Nginx, HAProxy, and Xray services.
- Do not claim end-to-end connectivity from a service-active check alone; the NS delegation, public key, SSH credentials, resolver path, and client handshake all need separate verification.
