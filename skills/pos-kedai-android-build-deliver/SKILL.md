---
name: pos-kedai-android-build-deliver
description: After pos-kedai Android changes, build & send release APK.
---

# POS Kedai Android — Build & Deliver Release APK

## When this applies
- The task changes code in the **kasir-android** app (specifically the `app-store` module) of the `pos-kedai` monorepo.
- This is for the **Android app**, NOT the website (website-kedai-ssh / landing page / kedai-backend). Never trigger this for web work.
- Trigger AFTER the code change is committed AND pushed to the remote branch.

## Repo facts
- Repo: `KedaiVPN/pos-kedai` (authenticated via `gh` CLI as KedaiVPN, device-flow login on VPS).
- Working dir: `/root/pos-kedai/kasir-android` (monorepo also has `kasir-api-go`).
- Feature branch: `init-kasir-api-and-android-13343540831831460467` (push here; if rejected, `git pull --rebase` then push again).
- Workflow file: `.github/workflows/build-store-apk.yml` — builds BOTH debug and release APKs for `app-store`.
- Artifact name: `app-store-apks` containing `debug/app-store-debug.apk` and `release/app-store-release.apk`.

## Procedure (deliver release APK after every app code push)
1. Commit + push the app change (conventional commit `feat:`/`fix:`/`style:`).
2. Trigger: `gh workflow run build-store-apk.yml --repo KedaiVPN/pos-kedai --ref init-kasir-api-and-android-13343540831831460467`
3. Get run id: `gh run list --repo KedaiVPN/pos-kedai --workflow build-store-apk.yml --limit 1 --json databaseId,status`. Wait ~5s after trigger before listing.
4. Poll (do NOT use `gh run watch` — it blocks the whole cell for 5-7 min and hits the 300s cell timeout). Poll in chunks:
   - Loop `gh run view <run_id> --repo KedaiVPN/pos-kedai --json status,conclusion` with `time.sleep(10-30)` between checks, max ~12-28 iterations per execute_code cell. If still `in_progress` when the cell nears 300s, STOP and re-run the poll in a fresh cell. Build typically completes in 5-7 minutes.
   - Stop when `status == "completed"` (check `conclusion == "success"`).
5. Download: `gh run download <run_id> --repo KedaiVPN/pos-kedai` into a fresh dir (e.g. `mkdir -p /root/apk_dl && cd /root/apk_dl && gh run download ...`).
6. Send the **release** APK to the user (Telegram Home): `MEDIA:/root/apk_dl/app-store-apks/release/app-store-release.apk`. Optionally also send debug APK.

## Pitfalls
- **Terminal wrapper failure**: the `terminal` tool's shell may fail with `cd: /tmp/apkcheck: No such file or directory` (exit 126) due to a shell profile/hook. Workaround: run git/gh commands via `execute_code` using `subprocess.run(cmd, shell=True, executable='/bin/sh')` instead of the `terminal()` helper. This is reliable.
- **Cell timeout**: any single execute_code cell caps at 300s. Never block a whole build (5-7 min) inside one cell. Trigger, then poll in separate short cells.
- Push can be rejected if remote advanced: `git pull --rebase origin <branch>` then push again. The app code lives only in `kasir-android/`, so rebasing is safe.
- Confirm the change is in `kasir-android/.../app-store/...` (e.g. `ui/screens/ReceiptScreen.kt`). If the edit touched only the website, do NOT run this workflow.
