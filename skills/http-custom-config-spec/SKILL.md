---
name: http-custom-config-spec
description: Use when analyzing or generating HTTP Custom .hc configs.
---

# HTTP Custom (.hc) configuration format & SlowDNS specification

## Overview & Scope
Use this skill when reading, reverse engineering, generating, or validating HTTP Custom (`.hc`) configuration files, especially for SlowDNS and SSH tunneling integrations.

## Deobfuscation & APK Analysis Pitfall
- **Dex2C / Function-to-C (`libf2c.so`) Protection**: High-security builds of HTTP Custom (v8.0.10+ / PairIP protected) compile critical Java methods (such as `MainActivity.onCreate`, `v(Intent)`, and Room database methods) into native ARM64 code inside `libf2c.so` (~14.5 MB). In JADX or REA, these appear as empty stubs with `native_method` markers.
- **Anti-tamper / Dynamic Unpacker (`libruntime.so`)**: Uses `ptrace`, `prctl`, and `mprotect` memory protection to prevent dynamic hooking and memory dumping.
- **Static Core Recovery**: Inspect string tables, resources (`resources.arsc`), and the reference implementations in `website-kedai-ssh/backend/utils/hc.cjs` and `generator.cjs` rather than trying to decompile obfuscated `libf2c.so` stubs.

## Binary `.hc` File Architecture (4-Layer Cipher Pipeline)

A `.hc` configuration file is a multi-layer encrypted binary envelope containing a JSON payload:

1. **Layer 1: XOR Obfuscation**
   - Repeating 11-byte key: `[0xE3, 0x82, 0xE4, 0xB8, 0xAD, 0xC3, 0x86, 0xF0, 0x9F, 0x92, 0x93]`.
   - Applied byte-by-byte to ASCII hex text representation.

2. **Layer 2: Outer AEAD Encryption (ChaCha20-Poly1305)**
   - Cipher: ChaCha20-Poly1305 AEAD.
   - Key: ChaCha Key #6 (`81342f558a6273bac4548d473f54c4ffc7c41747dee81369acab9c787d41ab9c`).
   - Nonce: 8-byte fixed `Buffer.alloc(8, 0xdb)`.

3. **Layer 3: Outer JSON Metadata Container**
   - **Modern Format ("new")**: `{ "cfg": { "content": "<hex>", ...metadata }, "verCfg": 57 }`.
   - **Legacy Format ("old")**: `{ "a": { "xy": "<hex>", "uv": "<hex>", ... } }` (where `uv` contains encrypted UUID).
   - **Metadata UI Switch Flags**:
     - `x` (boolean): Controls the "Payload kustom" (Custom payload) toggle switch in the UI. Must be `true` for SSH bug payload configs, and `false` for SlowDNS or direct configs without payload.
     - `s` (boolean): Controls SSL / SNI mode.
     - `aa` (boolean): Controls Enhanced Payload mode.
     - `y` (integer): Tunnel mode (1 = SSH).
     - `z` (integer): Connection mode (1 = Standard).

4. **Layer 4: Inner Content Payload Decryption**
   - `content` (or `xy`) is decrypted with ChaCha20-Poly1305 using Key #2 (`3380aa278b744ba5b529a7f32fa803e48749280dae378345d9b526cf1dbce372`) and nonce `0xdb`.
   - The resulting plaintext string is split by `[splitConfig]` (in modern format) or by UUID-derived separator (in legacy format) into 32 positional configuration fields.

## Positional Configuration Array (`FIELD_NAMES`)

The configuration fields are mapped strictly by index:
- `0`: `payload` (HTTP injection payload)
- `1`: `proxy` (Remote proxy host:port)
- `2`: `lockAllConfig` ("true" / "false")
- `3`: `blockedByRoot` ("true" / "false")
- `4`: `expiryTime` (Expiry timestamp or date)
- `5`: `noteEnabled` ("true" / "false")
- `6`: `notes` (User message / config notes)
- `7`: `sshField` (Format: `host:port@username:password`)
- `8`: `mobileDataAndLockProvider`
- `9`: `unlockUserAndPass` ("true" / "false")
- `10`: `ovpnConfig`
- `11`: `ovpnUserAndPass`
- `12`: `sni` (SSL/TLS SNI host)
- `13`: `unlockUserAndPass2`
- `14`: `psiphon`
- `15`: `blockedByHwid`
- `16`: `cloudconfig`
- `17`: `hwid`
- `18`: `name` (Configuration profile title)
- `19`: `blockArea`
- `20`: `connectionMode` ("0" Direct, "1" Payload, "2" SSL/TLS, "3" SSL+Payload)
- `21`: `blockedByPassword`
- `22`: `password`
- `23`: `extraSniffer`
- `24`: `psiphon2`
- `25`: `v2rayEnabled` ("true" / "false")
- `26`: `v2rayConfig` (Serialized JSON object when active)
- `27`: `version` (e.g. "645")
- `28`: `slowdnsEnabled` ("true" / "false")
- `29`: `slowdnsNameserver` (NS domain, e.g. `ns-sg1.example.com`)
- `30`: `slowdnsKey` (64-hex public key from `server.pub`)
- `31`: `slowdnsServer` (DNS resolver, e.g. `1.1.1.1:53` or VPS domain:53)

## SlowDNS Field Serialization & Encryption Rules
- **Encrypted Fields**: Unlike flags, the 3 SlowDNS values (`slowdnsNameserver`, `slowdnsKey`, `slowdnsServer`) MUST be encrypted individually with ChaCha20-Poly1305 Key #8 (`3d632a251c9820f2baf83e15498d27548fc67921cb437f8ce48505989378adea`) and nonce `0xdb`, then converted to a hex string.
- **Enabled Flag**: `slowdnsEnabled` remains plain text `"true"` or `"false"`.
- **Connection Mode (`connectionMode: "0"` for Direct SSH)**: In HTTP Custom, `connectionMode` controls whether the tunnel uses an HTTP proxy/payload wrapper and directly dictates the **Payload** chip under the "Metode" row:
  - `"0"` = **Direct SSH**: Direct connection without proxy or HTTP injection wrapper. For SlowDNS, `connectionMode` MUST be `"0"`. This unselects/disables the **Payload** chip in the UI.
  - `"1"` = **Payload (with Proxy)**: Automatically selects and activates the **Payload** chip in the UI. If set to `"1"` on SlowDNS, HTTP Custom assumes an HTTP payload proxy is expected and keeps the Payload method active.
  - `"2"` = **SSL / TLS**: Selects the **TLS** chip.
  - `"3"` = **SSL + Payload**: Selects both **TLS** and **Payload** chips.
  - *Pitfall note*: The error "Bukan file config yang valid atau gagal dibuka" is caused by newlines in `notes`, port `:53` in `slowdnsServer`, extra fields beyond index 31, or `unlockUserAndPass: "true"`, NOT by `connectionMode: "0"`.
- **Disable Custom Payload Toggle (`metadata.x: false`)**: SlowDNS carries traffic directly through DNS tunneling without HTTP payload injection. In outer JSON metadata (`cfg` object), boolean `x` controls the "Payload kustom" toggle switch in the UI. For SlowDNS, both `metadata.x: false` AND `connectionMode: "0"` MUST be set together so neither the "Payload kustom" toggle nor the "Payload" method chip is active.
- **Nameserver (NS) Domain Synchronization**: `slowdnsNameserver` must match the server's exact active delegated NS target (e.g. `ns-slowdns1.kedaissh.my.id`). If an account retains a stale NS domain from a previous server migration, the DNS tunnel queries will route to the wrong nameserver and fail silently while manual credentials connect.
- **Export vs Import Format Asymmetry (v8.x+)**: HTTP Custom maintains backwards compatibility to import `.hc` files generated via the classic 32-field ChaCha20/XOR pipeline. However, configs exported/saved directly from newer app versions (v8.0.10+ / v8.0.22) use a native binary stream container or app-specific keying inside `libf2c.so` which fails authentication in legacy static-key `.hc` decoders. Treat manual exports as app-side reference verification targets on device rather than expecting them to decrypt through the static ChaCha #6/#2 decoder pipeline.
- **App Version Parity (v8.0.10 vs v8.0.22)**: The core config parser, UI Activity/Fragment handling, and encryption schemas between HTTP Custom v8.0.10 and v8.0.22 are functionally identical (changes between them are confined to ping measurement bug fixes). APK evidence from v8.0.10 (build 914) applies directly to v8.0.22 behavior.
- **Production Push & Fix Confirmation Gate**: Never push speculative changes to `main` without device verification or concrete decompiled parser evidence. Specifically, never claim an import or UI toggle issue is fixed until a commit is actually authored, verified against regressions on standard protocols (SSH/VMess/VLESS/Trojan), and pushed to the remote branch.
- **Strict 32-Field Bound**: The array split by `[splitConfig]` MUST NOT exceed 32 elements (indices 0..31). Do not append DNS mode or extra tokens (e.g., as index 32); extra elements cause HTTP Custom to reject the config with "Bukan file config yang valid atau gagal dibuka". DNS type is an app-internal UI setting, not serialized in `.hc`.
- **Resolver Sanitization**: `slowdnsServer` MUST be plain host/IP without port `:53`.
- **Notes Single-Line**: The `notes` field must not contain `\n`.
- **Locked SSH Credentials (Dot-Hash)**: When `lockAllConfig` is `"true"` and `unlockUserAndPass` is `"false"`, the credentials in `sshField` are scrambled into dot-hash notation (`<combined>.<shift>`) to prevent extraction.
- **Regression recovery and verification boundary**: Preserve the default `v2rayConfig` encoding chain (`chacha_8_hex_nonce_default` + `easypro`) for regular VMess/VLESS/Trojan. Removing EasyPro globally caused user-confirmed import failures. Outbound-only JSON and a SlowDNS single-layer override also produced user-confirmed invalid imports; do not present either as a proven fix. Keep full V2Ray config (`outbounds` array) and baseline encoding until actual application import evidence supports a change. Encode/decode roundtrips prove internal consistency only, not HTTP Custom acceptance. The optional `encodings` property is an encoder input, not metadata serialized for the Android importer. To investigate the remaining SlowDNS toggle issue, obtain a failing generated `.hc` and a manually enabled/exported reference from the same app version; avoid further speculative production patches.
- **SlowDNS with V2Ray / Xray Sub-protocols (VMess / VLESS Port 80 Non-TLS)**:
  - SlowDNS can run over Xray/V2Ray in HTTP Custom without SSH.
  - When `slowdnsMode` is `"vmess"` or `"vless"`:
    - `sshField` MUST be empty (`""`).
    - `v2rayEnabled` MUST be `"true"`.
    - `v2rayConfig` MUST contain the serialized V2Ray outbound JSON configured for non-TLS WebSocket (`security: "none"`, port 80).
    - `slowdnsEnabled` MUST be `"true"` with `slowdnsNameserver`, `slowdnsKey`, and `slowdnsServer` encrypted normally with Key #8.
    - `connectionMode` remains `"0"` and `metadata.x` remains `false`.
