---
name: play-store-android-signing
description: Use when publishing Android app to Play Store.
---

# Play Store Android Signing & AAB Requirements

## Hard rules (Google‑enforced)
- **Publish format must be `.aab` (Android App Bundle)**, not `.apk`. Since 1 Nov 2021 all new apps & updates require it. Google generates per‑device split APKs at download time, yielding smaller downloads.
- `.aab` is produced by Gradle (`bundleRelease`), not by renaming an `.apk`.

## Two signatures (distinct)
| Key | Held by | Purpose |
|-----|---------|---------|
| **Upload key** | Developer (you) | Signs the `.aab` before upload to Play Console |
| **Signing key** | Google (Play App Signing) | Signs the final `.apk` delivered to users |

Play App Signing lets you rotate a compromised upload key without breaking installed apps. The signing key Google holds is what devices trust.

## Procedure (run at publish time, not during dev)
1. **Generate keystore once** and store it in ≥2 safe offline locations:
   ```bash
   keytool -genkeypair -v -keystore pos-kedai-release.jks -alias pos-kedai -keyalg RSA -keysize 2048 -validity 10000
   ```
   Record keystore password, key password, CN/alias. Never commit to git.
2. **Configure signing in app‑level `build.gradle.kts`**:
   ```kotlin
   android {
     signingConfigs { create("release") {
       storeFile = file("pos-kedai-release.jks")
       storePassword = "..."
       keyAlias = "pos-kedai"
       keyPassword = "..."
     } }
     buildTypes { getByName("release") { signingConfig = signingConfigs.getByName("release") } }
   }
   ```
3. **Add `.jks` / `.keystore` to `.gitignore`** so credentials never reach GitHub.
4. **Build the bundle**:
   ```bash
   ./gradlew bundleRelease
   ```
   Output: `app/build/outputs/bundle/release/app-release.aab`.
5. **Upload the `.aab`** to Play Console → Play App Signing auto‑enrolls.

## Critical pitfalls
- **Losing the keystore before Play App Signing is active = permanent inability to update the app.** Keep ≥2 copies in separate secure locations.
- Never publish a wrongly‑signed `.apk`; signature conflict causes rejection.
- `.aab` must be release‑signed; unsigned bundles are rejected.

## POS Kedai specifics
- The module `app-store` (package `com.kasirinaja.store`) is the only thing to publish; the admin app and Go backend stay off‑store.
- Consider renaming the package to `com.poskedai.store` **before first review** if you want a clean brand.
