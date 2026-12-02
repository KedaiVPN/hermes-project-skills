# Static repository audit recipe

Use this reference when a VPN/tunneling repository is suspected of containing an IP-gated installer, destructive denial branch, encrypted script, or packed binary and the user forbids execution.

## 1. Acquire safely

- Download a release/source archive into a new scratch directory.
- Record archive SHA-256 and repository revision metadata.
- Extract with archive tools only; do not invoke repository files during extraction.
- Keep the original archive and extracted tree immutable evidence.

## 2. Inventory before interpretation

For every file, record:

- relative path;
- size and SHA-256;
- `file`/magic type;
- script shebang, ELF architecture, or archive signature;
- executable imports and obvious embedded URLs.

A `.sh` suffix is not proof of a shell script. Verify the magic bytes first.

## 3. Packed or encrypted script loaders

For an ELF whose apparent purpose is to run a shell script:

1. Inspect ELF headers, sections, dynamic imports, relocations, and disassembly.
2. Search for `/bin/bash`, `-c`, `execvp`, environment re-execution, expiry checks, anti-tamper checks, and ARC4/RC4-like state-machine code.
3. Map encrypted data offsets through the ELF load mapping.
4. Reimplement only the observed byte transform in an offline analysis program.
5. Validate decoded control fields and integrity markers before accepting the decoded payload.
6. Write decoded bytes to a quarantine file for reading only; never execute or `source` it.

If validation fails, stop at the last verified layer. A partially printable output is not a decrypted script.

## 4. Archives

List archive members before extraction. For ZIPs, inspect the encryption flag per member. Extract encrypted members only with an explicitly authorized password found in repository code or user-provided material. Do not brute-force, crack, or bypass a password. Scan extracted text and binaries for the same high-risk patterns as the top-level tree.

## 5. SlowDNS/core classification

For `slowdns/` candidates:

- compare client/server SHA-256 against user uploads and deployed files;
- inspect Go build IDs and embedded source paths;
- identify DNSTT markers (`dnstt`, `Noise`, `KCP`, `smux`, `base32`, `pubkey-file`, `privkey-file`);
- read unit files as text and record upstream address, DNS port, domain placeholder, and key paths;
- do not infer HTTP Custom compatibility from a 64-hex public key or a successful native DNSTT session;
- require wire evidence showing the target app's QTYPE sequence and response format before calling a core compatible.

## 6. Report structure

Report in this order:

1. scope and non-execution guarantee;
2. acquisition/revision/hash evidence;
3. SlowDNS/core identity;
4. decoded or still-encrypted components;
5. IP/license gate and destructive capabilities with path/line evidence;
6. archive findings;
7. what remains unverified;
8. explicit operational conclusion and whether production was untouched.

Separate static capability from proven runtime causation. Redact credentials and private key material while retaining hashes and non-secret protocol identifiers.
