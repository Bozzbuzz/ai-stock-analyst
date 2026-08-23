# Task: W-V17 (P1) — AI Advisor: Migrasi Framework & Redesign Visual

Tanggal dibuka: 2026-08-23
Prioritas: TINGGI
Dibuka oleh: PM (via investigasi kode setelah laporan User: halaman `/advisor` "sama sekali tidak user friendly")

## Latar Belakang

User laporkan halaman `/advisor` tidak user-friendly. PM investigasi kode dan render langsung
(`templates/advisor_dashboard.html`, HTTP request nyata + headless browser) sebelum menyimpulkan apa pun —
ternyata akar masalahnya BUKAN cuma soal tata letak, tapi **bug fondasi struktural**:

### Bug Kritis: Bootstrap Dipakai Tapi Tidak Pernah Dimuat

`templates/advisor_dashboard.html` (dan kemungkinan besar `templates/risk_dashboard.html` — **cek juga saat
mengerjakan task ini**) dibangun HAMPIR SELURUHNYA pakai class Bootstrap 5 (`card`, `card-header`, `card-body`,
`row`, `col-lg-7`, `col-md-2-4`, `badge`, `btn`, `btn-outline-info`, dst) dan ikon **Bootstrap Icons**
(`bi bi-robot`, `bi bi-chat-dots-fill`, dst — bukan Font Awesome `fa-solid` yang dipakai halaman lain).

PM grep SELURUH folder `templates/` dan `web_app.py`: **nol referensi** ke Bootstrap CSS/JS atau Bootstrap
Icons CSS di manapun dalam aplikasi ini. Ini fakta di level source code (bukan dugaan visual) — jadi di
browser manapun, tanpa terkecuali:
- Grid `.row`/`.col-lg-*`/`.col-md-*` tidak menghasilkan layout kolom apa pun — konten numpuk vertikal
- `.card`/`.card-header`/`.card-body` tidak punya border/background/padding bawaan (kecuali elemen yang
  kebetulan juga pakai class custom `.glass-card` yang didefinisikan di `base.html`)
- `.badge`, `.btn`, `.btn-outline-*`, `.btn-primary` tidak dapat styling warna apa pun
- **Setiap ikon `bi bi-*` di halaman ini invisible/kosong** — tidak ada font/CSS yang menyediakan glyph-nya

`base.html` (dipakai semua halaman) sendiri sudah benar — pakai Tailwind CDN + Font Awesome + custom CSS
variables (dark glassmorphism), TIDAK pernah memuat Bootstrap. Jadi sidebar & header global tetap tampil benar,
tapi begitu masuk ke `{% block content %}` halaman Advisor, semuanya jadi kerangka HTML polos tanpa styling.
Ini kemungkinan besar penyebab UTAMA keluhan "tidak user friendly" — bukan cuma soal hierarki visual.

### Masalah Hierarki & Kohesi (setelah fondasi diperbaiki)

Selain bug di atas, struktur kontennya sendiri juga bermasalah:
- 5 stat card (Total Value, Fair Value Upside, Risk VaR, Returns, Technical Health) berbobot visual sama,
  berdesakan dalam satu baris — tidak ada yang menonjol sebagai info paling penting
- Banner makro (BI Rate/Inflasi/USD-IDR) bersaing ruang perhatian dengan baris stat card di atasnya
- Rekomendasi BUY/HOLD/SELL (kiri) dan panel chat (kanan) terasa seperti 2 widget terpisah yang ditempel,
  bukan satu pengalaman "advisor" yang menyatu

## Referensi Desain

PM sudah siapkan mockup visual yang memperbaiki KEDUA masalah di atas (fondasi Tailwind + hierarki/kohesi):

**https://claude.ai/code/artifact/1ec08659-e717-4773-978b-dace09cbc4c1**

2 artboard: layout populated (state utama) dan empty state (user belum punya holdings). Buka link ini dulu
sebelum mulai coding — semua keputusan visual di bawah merujuk ke sana.

## Scope Pekerjaan

### Bagian A — Migrasi Framework (WAJIB, prasyarat sebelum redesign visual)

1. Tulis ulang `templates/advisor_dashboard.html` dari Bootstrap classes ke **Tailwind utility classes native**,
   mengikuti pola yang SUDAH BENAR di `templates/watchlist.html` dan `templates/index.html` (jangan improvisasi
   konvensi baru — copy pola yang sudah ada: `glass-card`, warna via arbitrary value/Tailwind palette, dsb).
2. Ganti SEMUA ikon `bi bi-*` (Bootstrap Icons) dengan **Font Awesome `fa-solid fa-*`** yang sudah dimuat di
   `base.html` — cari padanan ikon yang setara (contoh: `bi-robot` → `fa-robot`, `bi-chat-dots-fill` →
   `fa-comment-dots`, `bi-arrow-up-circle-fill` → `fa-circle-arrow-up`).
3. **Cek `templates/risk_dashboard.html` juga** — kalau ternyata punya masalah yang sama (Bootstrap
   classes/ikon tanpa Bootstrap ter-muat), perbaiki juga di task ini sekalian (jangan buka task terpisah untuk
   bug yang identik).
4. Pastikan SEMUA elemen interaktif yang sudah ada (account selector, refresh, export, chat form, skeleton
   loading, macro banner, error/retry state, tombol CTA ke rebalancing) tetap berfungsi persis sama — ini
   migrasi framework visual, BUKAN penghapusan fitur. `web_app.py` dan endpoint API TIDAK perlu diubah kalau
   `id` elemen HTML yang dipakai JavaScript tetap sama.

### Bagian B — Implementasi Redesign (sesuai mockup)

1. **Hero Portfolio Snapshot** — ganti 5 stat card terpisah dengan SATU panel dominan: Total Portfolio Value
   besar sebagai fokus utama, Fair Value Upside sebagai pill pendukung, lalu Risk/Returns/Technical Health
   sebagai 3 kolom kecil di sisi kanan dalam kartu yang SAMA (lihat mockup — jangan bikin 4 kartu terpisah lagi
   dengan cara lain).
2. **Macro banner didemosikan** — jadi strip tipis di BAGIAN BAWAH hero card (border-top, font kecil), bukan
   banner/card terpisah yang berdiri sendiri di atas.
3. **"Advisor Workspace" bersatu** — rekomendasi dan chat digabung dalam SATU `glass-card` pembungkus dengan
   SATU header bersama ("Strategic Advisor"), dipisahkan divider vertikal internal — bukan 2 card terpisah yang
   cuma ditaruh bersebelahan di grid.
4. **Featured pick** — rekomendasi dengan confidence tertinggi (atau BUY pertama) ditampilkan sebagai kartu
   besar menonjol di atas, sisanya sebagai list ringkas di bawahnya (lihat mockup).
5. **Empty state** — kalau user belum punya holdings sama sekali, tampilkan pesan onboarding ramah dengan CTA
   ke `/portfolio` (lihat artboard EmptyState di mockup), bukan halaman kosong/error.
6. **Chat quick-prompt chips** — tambahkan 2-3 chip pertanyaan contoh ("Bagaimana kondisi saya?", "Sebaiknya
   jual apa?") di atas input chat untuk membantu user non-teknis yang bingung mau nanya apa.

## Batasan Keras (Non-Negotiable)

- **Track A tetap kosong**: `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`,
  `modules/market_regime.py` — TIDAK BOLEH berubah (task ini murni frontend template).
- **Semua endpoint API (`/api/advisor/*`) tetap sama** — ini migrasi tampilan, bukan migrasi backend. Kalau
  butuh field baru dari API yang belum ada, laporkan ke PM dulu sebelum menambah endpoint baru.
- **Pertahankan warna semantik yang sudah ada**: emerald untuk BUY/bullish, red untuk SELL/danger, amber untuk
  warning, cyan-blue gradient untuk aksen utama — JANGAN bikin skema warna baru.
- **Jangan hilangkan fungsi apa pun** dari versi sebelumnya (account filter, skeleton loading, markdown chat,
  sessionStorage persist, error/retry state, CTA rebalancing) — pastikan semuanya tetap ada, cuma tampilannya
  yang berubah.
- Kalau ada keputusan visual di luar yang tercakup mockup (misal transisi/animasi baru) yang terasa perlu
  tapi tidak ada rujukannya, JANGAN berimprovisasi sendiri — laporkan ke PM, ini calon area yang bisa
  didiskusikan dengan tim design profesional nanti.

## Definition of Done / Checklist

- [ ] `templates/advisor_dashboard.html` 100% pakai Tailwind + Font Awesome, nol sisa class/ikon Bootstrap
- [ ] `templates/risk_dashboard.html` dicek; kalau ada masalah sama, diperbaiki juga (laporkan temuannya di response)
- [ ] Hero Portfolio Snapshot sesuai mockup (1 panel dominan, bukan 5 kartu terpisah)
- [ ] Macro banner didemosikan jadi strip di dalam hero card
- [ ] Advisor Workspace (rekomendasi + chat) jadi 1 card bersatu dengan header bersama
- [ ] Featured pick untuk rekomendasi confidence tertinggi
- [ ] Empty state onboarding untuk user tanpa holdings
- [ ] Quick-prompt chips di chat
- [ ] SEMUA fitur lama (account filter, skeleton, markdown, sessionStorage, error/retry, CTA rebalancing) tetap berfungsi — dites manual, bukan cuma dicek kodenya
- [ ] Screenshot before/after (pakai server sungguhan + browser, BUKAN cuma baca kode) untuk state populated DAN empty
- [ ] `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py` — **tidak berubah**
- [ ] `git status` bersih di branch kerja
- [ ] `pytest tests/ -v` semua pass
- [ ] Response ditulis di `docs/tasks/responses/2026-08-23-wv17-ai-advisor-redesign-response.md`, menyertakan raw output `git log --oneline`, `git status`, `git diff --stat`, Track A diff kosong, `pytest -v`, dan screenshot before/after — **screenshot WAJIB diambil dari server yang benar-benar jalan (`flask run` + browser), bukan cuma preview HTML statis**, supaya klaim visual bisa diverifikasi PM secara independen
- [ ] Response **TIDAK BOLEH** menulis "APPROVED" — siap diverifikasi secara independen oleh PM
