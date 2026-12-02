---
name: pos-kedai-landing
description: Use when updating POS Kedai landing page or its repo.
---

# POS Kedai Landing — update workflow

## Topologi live
- Repo lokal: `/root/pos-kedai-landing` → GitHub `KedaiVPN/POS-landingPage` (branch `master`).
- Live: systemd `pos-kedai.service` menjalankan `src/server.js` (Express, static dari `public/`). TIDAK ADA build step — file yang diedit di `public/` langsung live setelah disave.
- Domain resmi: `pra-register.poskedai.com` (Nginx reverse proxy ke `127.0.0.1:3000`, SSL via Certbot). STATIC ASSETS dikirim dengan `cache-control: max-age=14400`.

## Aturan saat mengganti gambar/aset
1. Izal hampir tidak pernah hard-refresh; WAJIB cache-bust query param pada referensi `<img>`/`<link>`/`<script>` di HTML (konvensi repo: `?v=N` — naikkan N tiap ganti aset; `app.js` sudah `?v=9`).
2. Selalu verifikasi byte live setelah push: `curl -s https://pra-register.poskedai.com/assets/img/<file>` bandingkan ukuran/hash dengan file lokal, dan `curl -s https://pra-register.poskedai.com/ | grep` referensi barunya. Jangan percaya 'sudah disave'.
3. Foto hero: `public/assets/img/shot-statistik.webp` di `.hero-visual > .hero-shot > img` (width `min(300px, 82vw)`, rotate -2.2deg). Webp-nya RGBA dgn rounded corner transparan baked-in → shadow WAJIB `filter: drop-shadow(...)` di img (bukan box-shadow kotak). Update atribut `width`/`height` di `index.html` ke dimensi asli file.
4. Encode webp via Pillow: `im.save(out, 'WEBP', quality=88, method=6)` (≈40KB untuk 714×1280).
5. Kalau aset butuh TRANSPARANSI: Telegram me-flatten PNG jadi JPEG hitam saat dikirim sbg foto — minta Izal upload file langsung ke VPS (`scp ... root@vps:/root/namafile.png`) lalu proses dari situ. Script konversi sudah ada: `scripts/fix_hero_bg.py` (crop bbox alpha≥128 + inset 8px utk strip noise remove-bg, resize 720w, webp alpha q88). Verifikasi hasil: alpha sudut=0, alpha tepi≥250, fringe warna indeks palette=0.
6. Riwayat foto hero: mockup fisik ditolak ('HP di dalam HP'), PNG-via-Telegram ditolak (bg hitam). Yang live (Sep 2026): PNG transparan asli dari Izal dikonversi webp alpha (`?v=4`, 720×1515). Kalau ganti lagi: proses dari file upload VPS, JANGAN generate mockup sendiri, naikkan `?v=N`.
6. Pelajaran 'HP di dalam HP': JANGAN bungkus foto hero dengan frame HP CSS (`.phone`/`.phone-notch`) — fotonya sudah berisi HP fisik. Markup sekarang: `.hero-visual > .hero-shot > img`, CSS `.hero-shot` = kartu rounded 22px + shadow + rotate(-2.2deg), width `min(300px, 82vw)`, img `height:auto`. Kelas `.phone*` sudah dihapus dari style.css.

## Catatan environment
- Vision tool bisa disabled di model aktif (error `vision_disabled`): inspeksi gambar via PIL (ukuran/mode/hash/diff) di terminal, bukan vision_analyze.
- git sudah terautentikasi sebagai KedaiVPN via `gh auth git-credential`.
