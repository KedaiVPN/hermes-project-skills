---
name: website-pos-kedai
description: Use when updating POS Kedai marketing site.
---

# POS Kedai Marketing Website — build & extend workflow

## Topologi
- Repo lokal: `/root/website-pos-kedai` → GitHub `KedaiVPN/website-pos-kedai` (branch `main`).
- **Next.js app** (TypeScript, `app/` router) — WAJIB `npm run build` setelah edit file `.tsx` komponen, bukan static.
- Server: systemd `website-pos-kedai.service`, port 3001. Menjalankan standalone Next.js build.
- Publik: `https://poskedai.com` (Nginx reverse proxy + SSL Certbot). Lokal: `http://127.0.0.1:3001/`.
- Asset cache: `max-age=14400` (4 jam). Izal jarang hard-refresh.
- **Build artifacts** (`.next/`, `node_modules/`, `.vercel/`) — WAJIB ada di `.gitignore`, jangan commit.

## Design system (WAJIB konsisten antar halaman)
- Warna utama: `#29544B`; aksen: `#ff5400`.
- Font: Plus Jakarta Sans (Google Fonts).
- CSS shared: `public/css/style.css`; JS: `public/js/main.js` (reveal-on-scroll via `[data-reveal]`).
- Logo: `public/img/logo.png`.
- Footer: class `foodnoms-footer` — brand stacked (POS/KEDAI), footer-nav-grid 2 kolom (Dukungan + Tentang), social-links, copyright. Setiap halaman HARUS pakai struktur footer yang sama persis dengan `index.html`.
- Halaman utama (`index.html`) adalah sumber kebenaran untuk struktur header nav dan footer. Copy dari sana, jangan buat markup sendiri.

## Workflow: buat halaman baru
1. **Ekstrak konten** dari sumber (lihat "Content extraction" di bawah).
2. **Buat file HTML** di `public/<page>.html`. Copy `<header class="header">` dan `<footer class="foodnoms-footer">` persis dari `public/index.html`.
3. **Update nav header** di `index.html` dan semua halaman lain untuk link ke halaman baru.
4. **Update footer** di `index.html` dan semua halaman lain — tambah link di kolom footer yang sesuai.
5. **Commit & push**: `git add public/<page>.html public/index.html && git commit -m "feat: add <page> page" && git push origin main`.
6. **Verifikasi live**: `curl -s http://127.0.0.1:3001/<page>.html | grep -o "<title>[^<]*</title>"`.

## Content extraction
- **Google Docs**: `curl -sL "https://docs.google.com/document/d/<DOC_ID>/export?format=txt" > /tmp/<name>.txt` — mengembalikan plain text bersih. `web_extract` dan `browser_snapshot` GAGAL pada Google Docs (iframe terproteksi, hanya ~514 chars).
- **PDF**: `read_file` bisa ekstrak teks PDF, tapi font ToUnicode map bisa rusak → teks garbled. Jika sumber asli adalah Google Docs, pakai export endpoint di atas (lebih bersih).
- JANGAN minta user paste isi dokumen — ekstrak sendiri via terminal/skill.

## Image & Asset Optimization

**Context**: Next.js with `<Image>` component (auto-optimization, srcset, WebP conversion). All mockup/logo assets must be WebP.

### Workflow: Compress & Migrate Assets

1. **Identify images to optimize**: search repo for `<img src="/img/...jpg|png"` or file-list the `public/img/` directory.
2. **Compress using Python PIL** (available on host):
   ```python
   from PIL import Image
   import os
   
   img_dir = "/root/website-pos-kedai/public/img"
   
   # Logo: resize to height=80px (fits 40px @2x retina) + WebP 90 quality
   logo = Image.open(os.path.join(img_dir, "logo.png")).convert("RGB")
   logo = logo.resize((logo.width * 80 // logo.height, 80), Image.Resampling.LANCZOS)
   logo.save(os.path.join(img_dir, "logo.webp"), "WEBP", quality=90)
   
   # Mockup images (app screens): resize width to 460px (2x Retina for 230px display) + WebP 82 quality
   for fname in ["app-dashboard.jpg", "app-pembayaran.jpg", "app-notifikasi-stok.jpg", "app-laporan-shift.jpg", "app-statistik.jpg"]:
       img = Image.open(os.path.join(img_dir, fname)).convert("RGB")
       img = img.resize((460, int(460 * img.height / img.width)), Image.Resampling.LANCZOS)
       img.save(os.path.join(img_dir, fname.replace(".jpg", ".webp").replace(".png", ".webp")), "WEBP", quality=82)
   
   # Google Play badge: WebP 85 quality
   badge = Image.open(os.path.join(img_dir, "google-play-badge.jpg")).convert("RGB")
   badge.save(os.path.join(img_dir, "google-play-badge.webp"), "WEBP", quality=85)
   ```
   **Typical gains**: logo 158KB → 2.8KB (98% reduction), mockups 60–85KB → 12–31KB (60–70% reduction).

3. **Migrate `<img>` to `<Image>` in React components**:
   - Add import: `import Image from 'next/image'`.
   - Replace all plain `<img src="/img/xxx.jpg">` with `<Image src="/img/xxx.webp" width={W} height={H} />`.
   - **Above the fold** (hero center, logo): add `priority` + `loading="eager"` (tells Next.js to preload immediately).
   - **Below the fold** (feature cards, bottom imagery): add `loading="lazy" decoding="async"` (defers decode until viewport).
   - **Always set width/height** explicitly to prevent CLS (Cumulative Layout Shift).

4. **Update `next.config.js`** (if needed): ensure `experimental.optimizeCss = true` is set for auto-critical CSS extraction.

5. **Clean up old files**: delete all `.jpg` and `.png` versions after migration to `.webp` is live.

6. **Build, restart, verify**:
   ```bash
   npm run build
   systemctl restart website-pos-kedai.service
   curl -sI http://localhost:3001/ | grep -E "Cache-Control|Content-Encoding"
   ```

### Scroll Reveal Animation Timing

**Initial CSS state matters**: Set `[data-reveal] { opacity: 0; transform: translateY(40px); }` in initial state. **PITFALL**: if you set `opacity: 1` in initial CSS to avoid blank-screen flicker when JS is slow, animations become invisible — only `translateY(40px)` moves, which is imperceptible. Use JS fallback instead (see below).

**CSS transition duration**: 0.8s with `cubic-bezier(0.22, 1, 0.36, 1)` (ease-out) feels smooth and noticeable — faster than 0.6s, slower than 1s for standard reveal.

**Stagger timing**: Cards reveal with 150ms delay per index (`index * 150ms`). 120ms was too tight; 150ms lets user perceive the sequence clearly.

**Root margin**: Use `{ threshold: 0.1, rootMargin: '0px 0px -50px 0px' }`. Negative bottom margin triggers reveal 50px BEFORE element enters viewport, so animation starts as user scrolls down — more noticeable than triggering at threshold alone.

**JS unavailable fallback**: Add inline script in `<head>` to set `document.documentElement.classList.add('js-active')` immediately, then in CSS use `html:not(.js-active) [data-reveal] { opacity: 1 !important; transform: none !important; }`. If JS fails to load or run, content is still visible without animation.

**Hero phone scrub smoothing**: Add `transition: transform 0.1s linear, opacity 0.1s linear` to `.android-phone` so JS-driven transform updates (scroll scrub) interpolate smoothly instead of jumping per event.

### Pitfalls

- **Animation opacity 1 in initial CSS**: setting `opacity: 1` on `[data-reveal]` to prevent blank-screen flicker is a trap — the element becomes fully visible from page load, and only the `translateY` moves (imperceptible). Use JS-available fallback CSS instead: `html:not(.js-active) [data-reveal] { opacity: 1 !important; }` so content is visible only if JS has NOT run after ~100ms.
- **RootMargin margin direction**: use negative bottom margin (`-50px`) to trigger BEFORE element enters, not after. Positive margin (e.g., `50px`) triggers too late — user sees element appear without animation.
- **Plain `<img>` in Next.js**: Next.js does NOT auto-serve WebP or optimize unless wrapped in `<Image>`. Browser still downloads full-res source. Migrate ALL images to `<Image>` component.
- **No `width`/`height`**: omitting these causes CLS; browser cannot reserve space before decode. Always set explicit dimensions.
- **`priority=true` on everything**: only use on above-the-fold; rest should be `lazy`. Too many `priority` images defeat preloading.
- **Resize dimension mismatch**: if mockup CSS shows width 230px, source should be 460px (2x Retina), NOT 592px or 1280px. Mismatches waste bandwidth or create blur.
- **JPEG instead of WebP**: Next.js Image component does NOT auto-convert if source is JPEG; you must convert to `.webp` manually. Plain `<img src=".jpg">` in Next.js still loads full JPEG.
- **Cache verification confusion**: after push, CDN/systemd cache may serve old bytes for 4 hours (max-age=14400). Verify with `curl -sI http://localhost:3001/ | head -20` before blaming code.
- **GIF/PNG icons**: keep small PNG icons as-is for favicon/metadata; only convert photography/app-screen PNG to WebP.
- **Hero mockup scrub not smooth**: if JS animates `.android-phone` transform on every scroll event, updates jump discretely. Add CSS `transition: transform 0.1s linear` to smooth interpolation between JS updates.

## SEO & AI SEO (Next.js App Router)

Domain produksi = **`https://poskedai.com`**. SEMUA URL SEO (canonical, sitemap, robots, OG, JSON-LD, llms.txt) HARUS memakai domain ini — bukan subdomain pra-rilis yang sedang aktif. Saat domain diarahkan nanti, sinyal SEO sudah menunjuk ke tempat yang benar.

File yang dikelola:
- `public/robots.txt` — `Allow: /` + Allow eksplisit untuk GPTBot, PerplexityBot, ClaudeBot, Google-Extended; baris `Sitemap: https://poskedai.com/sitemap.xml`.
- `public/llms.txt` — ringkasan produk + link penting (termasuk `/pricing.md`) sesuai spesifikasi llms.txt.
- `app/sitemap.ts` — export default `MetadataRoute.Sitemap`, baseUrl `https://poskedai.com`.
- `app/layout.tsx` — `metadataBase`, `openGraph`, `twitter`, `keywords`, `robots`.
- JSON-LD via `<script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(schema) }} />`: `Organization` + `SoftwareApplication` di `/`, `FAQPage` di `/faq`.
- Metadata per-halaman + `alternates.canonical: 'https://poskedai.com/<path>'` di tiap `app/**/page.tsx`.

**Aturan penempatan konten (preferensi Izal, keras):** blok konten AI-extractable (Definition Block 40–60 kata, Comparison Table) TIDAK BOLEH di landing page (`/`) — Izal menilai landing page jadi "jelek banget". Tempatkan keduanya di **paling bawah halaman `/faq`** sebagai penutup, sebelum `<Footer />`, memakai container `faq-container`/`faq-header` agar konsisten.

## Pitfalls
- **Konten SEO merusak landing page**: jangan pernah menaruh Definition Block / Comparison Table / blok teks panjang di `/`. Landing page harus tetap clean (Hero → Features → Testimonials → CTA). Blok SEO ditaruh di penutup `/faq`.
- **`grep -c` memutus rantai verifikasi**: `grep -c` mengembalikan exit code 1 saat 0 match, sehingga `cmd && echo ...` gagal senyap. Untuk cek jumlah kemunculan pakai `curl -s URL | grep -o "pattern" | wc -l` (selalu exit 0).
- **Footer link `href="#"`**: saat buat halaman baru, link footer di `index.html` sering masih `href="#"` → klik malah scroll ke atas, bukan pindah halaman. Selalu ganti ke path file nyata (`/terms.html`, `/privacy.html`, `/faq.html`, `/about.html`).
- **Footer tidak konsisten**: halaman baru cenderung pakai struktur footer berbeda dari landing page. SELALU copy footer dari `index.html` (class `foodnoms-footer`) — jangan buat markup footer sendiri. User sangat teliti soal konsistensi footer antar halaman.
- **Cache**: setelah push, verifikasi byte yang dilayani bukan versi cache. Izal hampir tidak pernah hard-refresh; jika dia laporkan "tidak berubah", cek header/byte yang dilayani dulu sebelum edit ulang.
- **Konten AI slop**: user minta halaman "rapi, elegan, profesional, dan tidak AI slop". Gunakan struktur yang clean, jangan over-decorate. Untuk halaman legal, pakai kartu putih di atas background `#f5f5f7` dengan heading section + underline subtitle. Untuk FAQ, pakai accordion sederhana (button toggle, +/- indicator rotasi 45deg jadi x, kategori uppercase dengan border bawah hijau `#29544B`).
- **Redundant footer / copyright di kartu konten**: jangan pernah menaruh copyright sekunder ("© ... All rights reserved") atau tombol "Kembali ke Dashboard" di dalam kartu konten halaman legal/informasi jika halaman sudah dibungkus oleh Footer global situs. Kartu konten harus bersih langsung menyatu ke footer situs tanpa elemen penutup ganda.
- **Jangan ubah `pos-kedai-landing`**: project ini (`website-pos-kedai`) adalah terpisah dari pra-register landing (`/root/pos-kedai-landing`, port 3000). Jangan campur adukkan dua repo.
