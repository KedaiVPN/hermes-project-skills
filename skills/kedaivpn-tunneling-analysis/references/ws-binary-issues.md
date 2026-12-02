# WebSocket Proxy Binary (`ws`) Known Issues

## `bufio.Scanner: token too long` Fatal Error

**Symptom**: Service `ws.service` fails on startup with:
```
FATAL: Akses ditolak: error reading IP list: bufio.Scanner: token too long
```

**Root cause**: The `ws` binary (Golang) reads an IP allowlist from a hardcoded URL. When that URL returns:
- HTML (e.g., Google Drive login page, "file not found" page)
- Very long JSON without newlines
- Any response with a single line >64KB (Go's `bufio.MaxScanTokenSize`)

...the scanner buffer overflows and the binary crashes.

**Diagnosis**:
1. Decompress binary: `upx -d /usr/bin/ws -o /tmp/ws_unpacked`
2. Extract URLs: `strings /tmp/ws_unpacked | grep -E 'https?://'`
3. Test each URL: `curl -sL <url> | head -n 10`
4. Identify URL returning HTML or oversized response

**Known bad URLs**:
- `https://drive.google.com/uc?id=1Yh1Z8De5vgGGI6YvWRsVnvDo6TvSZR_f` (returns Google Drive HTML login page, not plain text IP list)

**Fix**:
- Replace binary with version that uses a working license endpoint
- The repo `KedaiVPN/rainbow` commit HEAD (as of 2026-10) ships the broken v1 binary (3.4MB, SHA256 `15c354958db9a0c1fdb4c170a9b0a862f006d4d77f66fbff3c98fc287eee5122`)
- Working v2.2 binary (1.8MB) uses different Google Drive ID that still returns valid plain text

**Prevention**: Before committing binaries to repo, test all embedded URLs with `curl` to ensure they return expected plain-text format, not HTML redirects.
