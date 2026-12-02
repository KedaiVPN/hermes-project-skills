---
type: skill
name: incremental-script-migration
description: Use when updating shell scripts from plaintext and pushing.
category: software-development
---

# Incremental Script Migration

Use this workflow for staged, incremental updates to shell scripts, especially when plaintext source coexists with encrypted or compiled files in the repo. Izal prefers focused changes pushed one concern at a time so each can be tested before continuing.

## Workflow

### 1. Establish the source of truth
Use the plaintext source file provided by the user. Apply patches directly to it; do not replace it with a repo copy if that copy is encrypted, compiled, or otherwise unreadable. If the supplied source is missing, ask the user instead of reconstructing or inventing a replacement.

**Pitfall**: When the repository tracks compiled SHC binaries (ELF executables) alongside or in place of plaintext scripts, standard file editing tools (`write_file`, `patch`, `read_file`) cannot read or patch them in place. Remove or overwrite the binary directly with the compiled plaintext counterpart and verify file type (`file <path>`) and git staging status (`git ls-files -s`, binary-to-text transitions) before committing.

### 2. Handle octal escape sequences from SHC decryption
When decrypting SHC binaries (using `strace` or similar tools), non-ASCII UTF-8 bytes appear in stderr and output as literal octal escape strings like `\342\224\200` (three consecutive octal bytes representing `─` box-drawing character). These are stored as **literal text strings**, not as actual UTF-8 bytes.

**Fix**: Collect consecutive `\ooo` patterns (where `o` is 0-7), convert each sequence to a byte array, decode as UTF-8, and replace. Python pattern:
```python
import re
pattern = re.compile(r'(?:\\[0-7]{3})+')
def repl(match):
    octals = [int(x, 8) for x in re.findall(r'\\([0-7]{3})', match.group(0))]
    try:
        return bytes(octals).decode('utf-8')
    except UnicodeDecodeError:
        return match.group(0)
text = pattern.sub(repl, text)
```
Apply this across all decrypted plaintext files AND inside any zip archives (extract → fix → re-zip). Without this fix, bash scripts will display literal escape sequences instead of box-drawing characters, breaking terminal UI rendering.

**Pitfall**: `bash echo -e \342` does NOT interpret `\342` as a single octal byte — Bash `echo -e` only recognizes `\0342` (4-digit form). Terminal will print literal `\342` instead of the intended character. The fix must happen BEFORE execution, not by changing the bash code itself.

### 3. Diagnose immediate exits
Before changing logic based on a silent/instant exit, inspect the actual script and run `bash -n <script>` to rule out parse errors. Then trace the execution path around the first side effects and early-return conditions. Do not attribute an exit to API logic without verifying the exact script downloaded by the user and its current source.

**Pitfall**: Unclosed function braces, heredocs, or conditionals stop Bash parsing before any script statements execute; `screen` may only report that its session terminated. Run the syntax check against the current plaintext file, and again against the exact file copied into the repository.

### 4. Audit child installers and external dependencies before assigning root cause
- Trace license checks in every invoked child script, not just the top-level installer. A migrated API check in `setup.sh` does not migrate repository allowlist checks inside `tools.sh` or `menu/update.sh`; a child may exit before installing packages or menus.
- **Search for externally-sourced environment variables**: Patterns like `eval $(wget -qO- <url>)` or `source <(curl -sL <url>)` inject variables at runtime from external files (Google Drive, Gist, Pastebin). A variable like `$IZIN` may never appear in any repo file but still control license checks. Grep the entire repo for `eval.*wget`, `eval.*curl`, and `source.*curl` to find these indirect dependencies.
- **Pitfall**: Google Drive direct-download links (`/uc?id=...&export=download`) often return HTML virus-scan confirmation pages instead of the actual file when accessed with basic `wget -qO`. If an installer reports "unzip: cannot find <file>.zip" or "bad zipfile" immediately after a Google Drive download, the download succeeded but retrieved HTML, not the zip. Verify with `file <downloaded-path>` (expect "Zip archive", not "HTML document"). Fix by bundling the file in the repo, using `curl -sL` with redirect following, or instructing users to pre-download and host it.
- Locate the actual package-install command in provided plaintext. In this installer family, `tools.sh` explicitly lists `zip unzip`; absence of `unzip` on the VPS does not establish whether the license gate rejected execution or APT failed. Distinguish source-code possibilities from runtime-confirmed causes.
- Do not infer that SHC binaries contain different logic merely because they are compiled. Use supplied plaintext for static review, and require evidence before claiming it matches the deployed binary.
- Audit destructive and access-changing behavior before recommending another run: license-denial branches may delete `/root/*`; menu updaters may import SSH authorized keys from remote URLs, delete non-root shell users, and install remote-code cron jobs. Do not execute these scripts during read-only analysis. Never print tokens from environment/config payloads.
- Trace menu dependencies separately: the supplied menu updater uses `rclone` with remote `dr:` and password-protected `7z` extraction, not `unzip`. Verify availability and configuration rather than blaming every menu failure on `unzip`.
- Inspect error propagation: background spinners that suppress output and never `wait` for the child status can report success after failure. A trailing `clear` can mask a function's failed command; `set -e` with `((RETRY_COUNT++))` can exit on the first increment from zero. Do not treat a completion banner or duration log as proof of success.
- Treat `screen -S install ./setup.sh` as attached by default, not detached. A prompt waiting for input is not evidence of broken stdin. Likewise, SSH exit 255 after broad `pkill -f` is not proof of timeout; the pattern can match and terminate the remote command shell itself.

### 5. Validate API contracts, not assumptions when reviewing licenses and APIs
Inspect the actual endpoint implementation or a safe, real response before adding checks. Validate the success field, required metadata, and any service discriminator (for example, `tag == "tunneling"`) only if that field is actually present and its semantics are established. Prefer a JSON parser such as `jq` over regex parsing when available; handle HTTP failures, invalid JSON, empty fields, and network errors explicitly.

**Pitfall**: A path containing `/tunneling` does not prove the JSON response contains a `tag` field. Conversely, checking only `valid: true` may accept a license for a different service when the API's contract includes a discriminator. Confirm the contract before changing validation.

### 6. Preserve data boundaries
Before writing metadata, identify whether it is license/service-level or customer/account-level. Keep license metadata in separate paths from customer configuration and credentials; do not edit customer data unless explicitly requested.

### 7. Modify files inside zip archives
When a script or file is wrapped in a `.zip` and needs modification (e.g., updating Google Drive IDs, fixing encoding), extract the zip, modify all files inside, then re-zip with the same structure:
```bash
unzip -q archive.zip -d extract_dir
# modify files in extract_dir
cd extract_dir && zip -r ../archive.zip . && cd ..
rm -rf extract_dir
```
Always verify the re-zip preserves the original directory structure (file paths relative to archive root). Use `unzip -l` before and after to confirm.

### 8. Test before committing
- Run `bash -n <plaintext-source>`.
- Check heredoc delimiters and function boundaries around the changed sections.
- **Pitfall**: When editing text inside multiline string assignments (`TEXT="..."`), verify the closing quote remains intact. Using sed to modify a line like `"curl -s` → `curl -s` can accidentally delete the closing quote if it appears on the same line, causing everything after to be treated as string content and producing parse errors hundreds of lines away.
- Use static or mocked tests for license response cases: valid expected tag, invalid tag, invalid license, missing fields, malformed JSON, and network failure.
- Copy the validated source into the target repo, then run `bash -n` against the repo copy.
- Review `git diff --check`, `git diff`, and `git status` before staging.
- **Pitfall**: When reformatting UI headings, banners, or comments in scripts managed by an updater (`update.sh` / `update_api_module`), check every case-sensitive `grep` verification string the updater expects before committing — changing casing (e.g. `"Setup Telegram Bot"` to uppercase `"SETUP TELEGRAM BOT"`) causes the updater to reject the download with a false failure and leave the previous script on disk. Keep each verify string intact (in a header comment if the visible banner changes) and run a verify-string check alongside `bash -n`.

### 9. Separate updater delivery from feature activation
When a script updater refreshes an optional service manager, update only the manager/helper files. Do **not** call `enable`, create a systemd unit, generate keys, bind ports, or alter firewall/NAT state from the updater unless the user explicitly requires automatic activation.

- Keep activation behind the feature's explicit menu/action. This lets an existing server update safely even when it has never configured the optional service.
- Write a regression test that rejects activation commands in the updater and proves a fresh-state fixture can activate only when explicitly invoked.
- Make updater messages describe only work actually performed. Never claim that a prior configuration was preserved when activation was not attempted or no prior state existed.

**Pitfall**: Treating a manager refresh as a migration runs privileged side effects on every update; optional services can fail because their port, DNS delegation, or host prerequisites have not been chosen yet.

### 10. Vendor runtime artifacts: distribute only what the manager executes
When an official vendor archive contains a runtime binary plus an installer, documentation, or unrelated files, extract and audit the runtime artifact once, then track/deliver only that artifact if the repository manager does not execute the rest of the bundle.

- Pin the exact runtime binary hash in the manager and verify it after download, before installation.
- Do not retain the vendor archive just for convenience when its installer is deliberately not used; this avoids shipping unneeded executable paths and obscures the actual runtime contract.
- Add tests that reject archive extraction and archive tracking when the delivery model is direct-binary; assert the exact tracked binary hash instead.
- Retain cleanup only for prior archive paths as a migration compatibility step, not as the normal install path.

**Pitfall**: Bundling a vendor `install.sh` beside a custom manager creates two conflicting installation contracts; future maintainers may execute the unaudited path instead of the tested one.

### 11. Commit and push one concern at a time
Stage only the intended file(s). Use a concise commit message describing one logical change, then push the requested branch. Verify the push result (remote ref/commit) before reporting success. After one focused update is pushed, wait for the user's test or next direction before bundling additional repo adjustments.

### 10. Testing pushed script changes on a VPS
When the user tests a pushed script on a remote VPS:
- **GitHub raw URLs are CDN-cached**. Instruct the user to download with a cache-buster: `curl -sSL "https://raw.githubusercontent.com/.../setup.sh?v=$(date +%s)" -o setup.sh`
- If the user reports unexpected behavior (old messages, old logic), ask whether they used a cache-buster. CDN cache can serve stale script versions for hours.
- **Troubleshooting stuck installations**: Before modifying code, analyze read-only first: check `screen -ls` for stuck sessions, inspect file states (`/root/domain`, `/etc/xray/domain`, log files), check process states (`ps aux | grep setup`), and review bash history. Identify whether prompts are waiting for input, whether expected files were created, and whether the running script version matches the repo.

### 11. Migrating from file-based to API-based license checks
When migrating bash scripts from a plaintext file (`curl <url>/ip | grep $MYIP | awk '{print $2}'`) to a JSON API:
- **Prefer backward-compatible plaintext endpoints** over forcing all consumers to parse JSON. Create an endpoint (e.g., `/api/check/izintxt`) that returns the same line-based format: `### client_name expired_date ip_address label`
- This allows existing `grep | awk` pipelines to work without modification across dozens of scripts.
- Update the environment variable (`export IZIN=<new-plaintext-endpoint-url>`) in one central location (the externally-sourced config file) rather than patching every script that uses `$IZIN`.
- Only after verifying the plaintext endpoint works in production should you consider migrating individual scripts to parse JSON directly.

## Data and license reference

Keep VPS/script license metadata separate from customer accounts; for example, `/etc/xray/license_client` and `/etc/xray/license_exp` are not customer account records. For Vercel license endpoint and response details, see `references/license-api.md`.
