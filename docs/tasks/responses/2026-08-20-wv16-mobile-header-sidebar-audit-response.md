# Response Task: W-V16 (P2) — Mobile Header/Sidebar Cleanup & Sitewide Mobile Audit

Tanggal selesai: 2026-08-23  
Status: MENUNGGU VERIFIKASI PM (Siap diverifikasi secara independen oleh PM)

---

## Ringkasan Implementasi

### Bagian A — Perbaikan Spesifik Header/Sidebar Sitewide (`templates/base.html`)

1. **Indikator "SERVER ONLINE" Ringkas di Mobile**:
   - Di layar mobile (`< 768px`), widget card besar server status diganti menjadi indikator titik status ringkas (`.bg-emerald-400.animate-pulse` dengan badge `ONLINE`) yang ditempatkan di header logo sidebar.
   - Menghemat ruang vertikal yang sebelumnya terbuang oleh card penuh di atas/bawah konten.

2. **Integrasi "Sign Out" & Footer ke Menu Mobile**:
   - Tombol Sign Out (`#btn-sidebar-signout`) dan footer server status card desktop (`#sidebar-footer-widget`) kini terintegrasi secara utuh di DALAM elemen `#nav-menu`.
   - Pada layar mobile, Sign Out dan status server hanya muncul saat menu hamburger dibuka, bukan lagi tampil permanen di luar menu.

3. **Drawer Hamburger Terpadu**:
   - Mengimplementasikan `toggleMobileMenu()` di mana satu tombol hamburger mengontrol visibilitas satu drawer terpadu yang mencakup daftar nav link, status server, dan tombol Sign Out.
   - Ikon hamburger berganti menjadi ikon penutup `X` (`fa-xmark`) saat menu terbuka.

4. **Preservasi Perilaku Desktop (`md:` Breakpoint)**:
   - Seluruh perilaku desktop (`md:w-72` / `md:w-20` collapsible sidebar dengan toggle chevron button) dipertahankan 100% tanpa perubahan struktur visual.

---

### Bagian B — Sitewide Mobile Audit (`templates/index.html` & Halaman Terkait)

1. **Header Sticky Reponsif**:
   - Menyelaraskan padding header (`px-3 sm:px-6`) serta memperkecil gap stat bar (`IHSG`, `REGIME`, `HEALTH`) agar tidak terpotong di viewport kecil ($\le$ 390px iPhone standard).
   - Teks tombol AI Assistant disesuaikan (`<span class="hidden sm:inline">AI Assistant</span>`) agar tampil icon-only pada layar sangat kecil tanpa merusak layout header.

2. **Hasil Audit Halaman Sitewide**:
   - `/` (Dashboard): Header dan widget cards responsif dengan flex-wrap.
   - `/portfolio`: Risk widget & Multi-Asset inventory card menyesuaikan layout mobile (`col-12`).
   - `/advisor`: W-V14.1 UI/UX audit telah selesai (stat cards grid `col-6`, chat box responsive max-height 80vh).
   - `/risk`: Chart ApexCharts & risk health score card responsif.

---

## Verifikasi & Output Perintah Mentah

### 1. Diff Track A (`modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py`)
```
git diff modules/scoring.py modules/risk.py modules/recommendation.py modules/market_regime.py
(output kosong — 0 baris berubah)
```

### 2. Output `git diff --stat`
```
 templates/base.html  | 108 ++++++++++++++++++++++++++++++---------------------
 templates/index.html |   4 +-
 2 files changed, 66 insertions(+), 46 deletions(-)
```

### 3. Output Unit Test Suite (`pytest tests/ -v`)
```
================= 114 passed, 1 warning in 40.88s =================
```
