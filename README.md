# Hermes Project Skills

Koleksi **25 skill aktif** untuk [Hermes Agent](https://github.com/NousResearch/hermes-agent) yang mencakup workflow pengembangan, deployment, operasional, dan analisis project **POS Kedai**, **KedaiVPN / Kedai SSH**, **Payment Gateway (QRIS)**, serta **infrastruktur VPS & Hermes**.

Seluruh skill disusun mengikuti struktur native Hermes (`skills/<nama-skill>/SKILL.md` + `skills.sh.json`), sehingga kompatibel langsung dengan `hermes skills tap`, `hermes skills install`, maupun instalasi ke **profile mana saja** (`default` atau custom profile seperti `~/.hermes/profiles/<nama-profile>/`).

---

## Cara Install Cepat (Copy-Paste Prompt ke Hermes Agent)

Salin salah satu prompt di bawah ini lalu kirim langsung ke chat Hermes Agent (CLI, TUI, Desktop, atau Telegram). Di dalam session Hermes yang memakai profile aktif, `$HERMES_HOME` otomatis mengarah ke direktori profile yang sedang berjalan (bukan hanya `default`).

### 1. Prompt Install Semua Skill (Otomatis ke Profile yang Sedang Aktif)

```text
Tolong install semua skill dari repository GitHub https://github.com/KedaiVPN/hermes-project-skills ke direktori skills profile Hermes yang sedang aktif saat ini (resolve dari $HERMES_HOME/skills/, jangan hardcode ~/.hermes jika sedang berjalan di profile lain). Clone repo ke direktori sementara lalu jalankan install.sh dan hapus folder sementara setelah selesai:
tmp_dir=$(mktemp -d) && git clone --depth 1 https://github.com/KedaiVPN/hermes-project-skills.git "$tmp_dir/repo" && bash "$tmp_dir/repo/install.sh" && rm -rf "$tmp_dir"
Setelah selesai, verifikasi isi folder "$HERMES_HOME/skills/" dan pastikan seluruh 25 skill sudah terpasang.
```

### 2. Prompt Install ke Profile Tertentu (dari Session Mana Saja)

Ganti `<nama-profile>` dengan nama profile tujuan (misalnya `natasha`, `kerja`, dll.):

```text
Tolong install semua skill dari repository GitHub https://github.com/KedaiVPN/hermes-project-skills ke profile Hermes `<nama-profile>`. Jalankan:
tmp_dir=$(mktemp -d) && git clone --depth 1 https://github.com/KedaiVPN/hermes-project-skills.git "$tmp_dir/repo" && bash "$tmp_dir/repo/install.sh" --profile <nama-profile> && rm -rf "$tmp_dir"
Setelah selesai, verifikasi dengan `hermes -p <nama-profile> skills list`.
```

### 3. Prompt Install Skill Tertentu Saja

Ganti `<nama-skill-1>` dan `<nama-skill-2>` sesuai kebutuhan (tambahkan `--profile <nama-profile>` sebelum nama skill jika ingin menargetkan profile lain):

```text
Tolong install skill `<nama-skill-1>` dan `<nama-skill-2>` dari repository https://github.com/KedaiVPN/hermes-project-skills ke direktori skills profile aktif ($HERMES_HOME/skills/). Jalankan:
tmp_dir=$(mktemp -d) && git clone --depth 1 https://github.com/KedaiVPN/hermes-project-skills.git "$tmp_dir/repo" && bash "$tmp_dir/repo/install.sh" <nama-skill-1> <nama-skill-2> && rm -rf "$tmp_dir"
Lalu verifikasi file SKILL.md masing-masing sudah terpasang.
```

### 4. Prompt Tambah sebagai Source Tap Hermes

```text
Tambahkan repository KedaiVPN/hermes-project-skills sebagai custom tap Hermes untuk profile aktif dengan perintah `hermes skills tap add KedaiVPN/hermes-project-skills`, lalu cek hasilnya dengan `hermes skills tap list`.
```

---

## Cara Install Manual via Terminal / Hermes CLI

### Opsi A — Installer Satu Baris (Mendukung Multi-Profile)

Menginstall seluruh 25 skill ke `${HERMES_HOME:-$HOME/.hermes}/skills/`:

```bash
curl -fsSL https://raw.githubusercontent.com/KedaiVPN/hermes-project-skills/main/install.sh | bash
```

Install ke **profile tertentu** (misalnya profile `natasha` -> `~/.hermes/profiles/natasha/skills/`):

```bash
curl -fsSL https://raw.githubusercontent.com/KedaiVPN/hermes-project-skills/main/install.sh | bash -s -- --profile natasha
```

Install ke subfolder kategori tertentu (misalnya `software-development`):

```bash
curl -fsSL https://raw.githubusercontent.com/KedaiVPN/hermes-project-skills/main/install.sh | bash -s -- --category software-development
```

Install skill pilihan saja:

```bash
curl -fsSL https://raw.githubusercontent.com/KedaiVPN/hermes-project-skills/main/install.sh | bash -s -- pos-kedai-android-build-deliver website-pos-kedai
```

### Opsi B — Via `hermes skills tap` & `hermes skills install`

Tambahkan `-p <nama-profile>` sebelum `skills` jika menargetkan profile selain `default`:

```bash
# Daftarkan repository sebagai tap Hermes (tambah -p <profile> bila perlu)
hermes skills tap add KedaiVPN/hermes-project-skills

# Cari skill dari tap
hermes skills search pos-kedai

# Install skill tertentu
hermes skills install KedaiVPN/hermes-project-skills/pos-kedai-android-build-deliver --yes
```

> **Catatan:** Beberapa skill operasional VPS/sistem (`9router-gateway-ops`, `dynamic-slowdns-httpcustom`, `fullstack-feature-planning`, `hermes-mission-dashboard-debugging`, `kedaivpn-tunneling-analysis`, `ubuntu-ssh-service-modern-setup`, `vps-web-deployment`) mendokumentasikan perintah `systemctl`, `/etc/ssh/`, atau pola shell admin yang memicu security scanner bawaan pada level trust `community`. Jika menginstall satuan lewat `hermes skills install`, tambahkan flag `--force --yes`, atau gunakan **Opsi A (`install.sh`)**.

### Opsi C — Clone Manual

```bash
git clone --depth 1 https://github.com/KedaiVPN/hermes-project-skills.git /tmp/hermes-project-skills
bash /tmp/hermes-project-skills/install.sh
rm -rf /tmp/hermes-project-skills
```

---

## Daftar Skill (25 Total)

### 1. POS Kedai (3)

| Skill | Deskripsi |
| --- | --- |
| `pos-kedai-android-build-deliver` | Build release APK `kasir-android` (`app-store`) dan kirim artefak setelah perubahan di repo `KedaiVPN/pos-kedai`. |
| `website-pos-kedai` | Workflow update, build Next.js, verifikasi cache, dan deploy website marketing `poskedai.com`. |
| `pos-kedai-landing` | Workflow update landing page pra-register `pra-register.poskedai.com` dan cache-busting aset statis. |

### 2. KedaiVPN & Tunneling (6)

| Skill | Deskripsi |
| --- | --- |
| `website-kedai-ssh-seo` | Aturan SEO, canonical domain `kedaissh.com`, metadata, dan routing SPA. |
| `licence-manager` | Pengembangan dan operasional KedaiVPN License Manager (`monitoring.kedaivpn.my.id`) dan receiver `dynamic/api/server.js`. |
| `kedaivpn-tunneling-analysis` | Audit statis aman (tanpa eksekusi) untuk repository tunneling `KedaiVPN/rainbow` dan `KedaiVPN/dynamic`. |
| `dynamic-slowdns-httpcustom` | Kontrak runtime, verifikasi checksum, dan konfigurasi SlowDNS HTTP Custom resmi di `KedaiVPN/dynamic`. |
| `http-custom-config-spec` | Spesifikasi format `.hc` HTTP Custom, cipher pipeline, dan integrasi SlowDNS. |
| `vpn-account-limit-lifecycle` | Isolasi state file dan lifecycle limit IP autolock, kuota bandwidth, serta expiry akun Xray/SSH. |

### 3. Payment Gateway & Merchant (3)

| Skill | Deskripsi |
| --- | --- |
| `multi-tenant-payment-gateway-platform` | Konversi payment API legacy menjadi platform QRIS multi-tenant (Telegram OAuth, MySQL, isolasi sesi). |
| `multi-provider-payment-gateway` | Ekstensi multi-provider QRIS (GoPay & ShopeePay) pada stack Express/React tanpa mengganggu gateway aktif. |
| `merchant-api-integration` | SOP integrasi API merchant pembayaran, keamanan kredensial/OTP, rekonsiliasi, dan isolasi deploy. |

### 4. VPS, Hermes & Social Media (3)

| Skill | Deskripsi |
| --- | --- |
| `9router-gateway-ops` | Operasional, troubleshooting, dan model switching LLM gateway `9router` di port `:20128`. |
| `hermes-mission-dashboard-debugging` | Debugging `hermes-mission-dashboard` (JSON parsing, CLI wrapper, SQLite cache, dan API endpoint). |
| `social-media-posting-cron-composio` | Penjadwalan konten Facebook & Instagram menggunakan Hermes cron dan Composio. |

### 5. Workflow & Engineering (10)

| Skill | Deskripsi |
| --- | --- |
| `vps-web-deployment` | Deploy aplikasi web di VPS (Nginx reverse proxy, SSL Certbot, systemd, dan verifikasi lokal/publik). |
| `web-ui-maintenance` | Perbaikan UI web produk yang sudah berjalan secara terfokus tanpa merusak behavior existing. |
| `fullstack-feature-planning` | Perencanaan fitur full-stack berbasis database (skema, API, UI) sebelum implementasi. |
| `incremental-script-migration` | Migrasi/update script shell bertahap termasuk penanganan file plaintext vs biner SHC. |
| `linux-bash-installer-resilience` | Pola ketahanan installer/updater bash Debian/Ubuntu (retry APT lock, TLS/mirror fallback). |
| `node-sqlite-webapp` | Stack web Node.js + `node:sqlite` bawaan tanpa kompilasi native untuk landing & panel admin ringan. |
| `ubuntu-ssh-service-modern-setup` | Konfigurasi OpenSSH & Dropbear multi-port di Ubuntu 22.04+/24.04 (`ssh.socket` bypass). |
| `play-store-android-signing` | Aturan signing key dan format `.aab` untuk rilis Android ke Google Play Store. |
| `reusable-components-fullstack` | Ekstraksi dan penyusunan komponen UI reusable lintas halaman. |
| `messaging-gateway-ops` | Diagnosa berbasis bukti untuk Hermes messaging gateway (Telegram dan platform terkait). |

---

## Struktur Repository

```text
hermes-project-skills/
├── README.md
├── LICENSE
├── install.sh
├── skills.sh.json
└── skills/
    ├── 9router-gateway-ops/
    │   └── SKILL.md
    ├── dynamic-slowdns-httpcustom/
    │   └── SKILL.md
    ├── ... (25 direktori skill)
    └── website-pos-kedai/
        └── SKILL.md
```

Setiap skill mengikuti format standar Hermes Agent (YAML frontmatter `name` + `description` + instruksi markdown beserta folder pendukung `references/` atau `scripts/` jika ada).
