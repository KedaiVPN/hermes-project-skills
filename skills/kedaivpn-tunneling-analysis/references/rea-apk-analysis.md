# REA-based HTTP Custom APK analysis

Use this reference when the working SlowDNS server is known to differ from the
candidate but its wire contract is not documented.

## Setup

1. Confirm the exact APK version/build and obtain the user-authorized APK file.
2. Hash it before inspection and preserve the original as read-only evidence.
3. Check the Node runtime that will launch REA:

```bash
node --version
npm --version
```

4. Read-only plan first:

```bash
npx -y rea-agents@latest setup --dry-run --json
```

5. If the Node engine is too old, install a supported official Node release in
an isolated prefix and run all later commands with that prefix first in `PATH`:

```bash
export PATH=/root/.local/node-v<supported>/bin:$PATH
node --version
```

6. Configure only the active agent and its skill destination:

```bash
npx -y rea-agents@<reviewed-version> setup \
  --yes --client hermes --skill-client hermes --skill --format json
```

7. Verify registration and skill identity:

```bash
npx -y rea-agents@<reviewed-version> doctor \
  --client hermes --skill --json
```

Require healthy Hermes registration and aligned skill identity. Missing native
providers are reported separately and do not invalidate the MCP registration.
Restart Hermes after changing its MCP configuration so tool discovery runs again.

## Static APK pass

Inspect the exact artifact without launching it:

```text
APK hash and size
AndroidManifest.xml
classes*.dex
lib/*/*.so
assets/ and resources.arsc
```

Search decompiled/static material for protocol anchors:

```text
SlowDNS, DNS, QTYPE, NULL, TXT, CNAME, NS, SRV, MX
Base32, Base64, QNAME, EDNS, MTU
Noise, ChaCha20-Poly1305, X25519, KCP, smux, Reed-Solomon
public key, nameserver, SSH, SocketException
```

Trace the smallest path from profile/config input to:

```text
DNS query construction
QNAME encoding
response QTYPE/RDATA parsing
session and mode dispatch
transport encryption/reliability
SSH socket creation
```

Record file/class/method evidence and unknowns. Do not treat names from an
obfuscated decompile as semantic proof.

## Correlation

Compare static findings against the PCAP fixture and synchronized daemon
journal:

- Match QTYPE and RR types.
- Match QNAME label limits and Base32 boundaries.
- Match mode/header candidates to traffic direction and timing.
- Match response parsing to NULL RDATA lengths.
- Match the final socket error to the last observed client/server event.

Keep the APK and server artifacts separate. The client can explain what it
expects; only a successful synchronized exchange proves that the server emits
it correctly.

## Safety boundary

Do not execute the APK, inject hooks, bypass application licensing, extract
private keys or user credentials, or modify the app as part of static protocol
interoperability work. If runtime observation is later authorized, isolate it
on a disposable emulator/device and record the exact side effects before use.

## Split APK and native-core notes

Treat an `.apks` upload as a ZIP split set: run `file`, `sha256sum`, `unzip -t`,
`unzip -Z1`, extract into a new scratch directory, and hash every member before
analysis. Inspect `base.apk` with JADX and the device-matching ABI split (for
example `split_config.arm64_v8a.apk`) separately; the transport core may live
only in the ABI split.

Supply a full JDK 17+ and REA's pinned `jadx-headless-mcp` 0.7.1 JAR for Android
analysis. Verify the JAR SHA-256 before setting `REA_JADX_MCP_JAR`; use a full
JDK, not a JRE, because the bridge requires `jdk.compiler`. Keep
`JAVA_HOME` and `REA_JADX_MCP_JAR` in the REA MCP server environment, then run
`rea doctor --client hermes --provider jadx --skill --json` before inspecting an
APK.

Search managed code for SlowDNS wrappers (`SlowDns`, `DNSPacketConn`,
`HTTPPacketConn`, `SocketProtector`, SSH codecs), then inspect native `.so`
libraries. When a library is Go c-shared, use static Go metadata inspection to
record GOOS/GOARCH, build tags, module replacements, and dependencies. JNI
exports can identify the real start/stop boundary even when managed method
bodies are empty or obfuscated. Compare client and server dependency/build
metadata as lineage evidence only; do not claim identical framing without
matching hashes or a verified shared build artifact.

For PairIP-protected APKs (classes invoking `Lcom/pairip/VMRunner;` where
high-level service wrappers show zero DEX instructions and custom
`SocketException` subclasses call native VM stubs), inspect unvirtualized
transport classes directly in DEX (such as `Lcom/trilead/ssh2/Connection;`,
`TransportManager`, `TransportConnection`, and `Ldev/epro/slowdns/Slowdns;`)
alongside `libaio.so` Go symbols (`acceptLocalStreams`, `sessionPool`,
`switchingPacketConn`). When parsing `resources.arsc` with `androguard`, call
`arsc.get_public_resources(pkg)` rather than `arsc.get_id(pkg, 'string', name)`
to resolve resource IDs reliably.

## HTTP Custom .hc configuration format

A `.hc` profile file uses multi-layer symmetric encryption and obfuscation:

1. **Outer XOR layer**: byte-by-byte XOR using repeated 11-byte key:
   `[0xe3, 0x82, 0xe4, 0xb8, 0xad, 0xc3, 0x86, 0xf0, 0x9f, 0x92, 0x93]`.
2. **Outer container AEAD**: ChaCha20-Poly1305 with Key #6 and 8-byte fixed nonce (`0xdb...`), parsing to JSON `{"cfg": {"content": "<hex>", ...}, "verCfg": 57}`.
3. **Inner payload AEAD**: content hex is decrypted using ChaCha20-Poly1305 Key #2, yielding fields delimited by `[splitConfig]`.
4. **SlowDNS field layout**:
   - Index 28: `slowdnsEnabled` (`"true"` / `"false"`).
   - Index 29: `slowdnsNameserver` (NS domain, e.g. `ns-sg1.example.com`).
   - Index 30: `slowdnsKey` (64-char hex public key).
   - Index 31: `slowdnsServer` (DNS resolver, e.g. `sg1.example.com:53`).
   - Fields 29, 30, and 31 are each individually encrypted with ChaCha20-Poly1305 (Key #8, nonce `0xdb...`) into lowercase hex strings before array joining.
   - Index 7: `sshField` format `host:22@username:password`.
   - Index 20: `connectionMode: "0"` (Direct SSH). Do not use `"1"` for SlowDNS; mode `"1"` activates the HTTP Proxy / Payload mode and selects the "Payload" method chip in the UI. Mode `"0"` correctly keeps Payload unselected.
   - Outer JSON metadata (`cfg`): `"x": false` to ensure the "Payload kustom" toggle switch is turned off.
   - Array bounds: The array has strictly 32 elements (indices 0..31). Do not append an index 32 for DNS mode/type; extra elements cause HTTP Custom to reject the file as invalid. DNS record type is an internal runtime UI setting.
   - Index 6 (`notes`): Must be single-line text without newline (`\n`).
   - Index 31 (`slowdnsServer`): Must be hostname/IP without `:53` port suffix.
