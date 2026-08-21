# Task: W-V16 (P2) — Mobile Header/Sidebar Cleanup & Sitewide Mobile Audit

Tanggal dibuka: 2026-08-20
Prioritas: SEDANG
Dibuka oleh: PM (via laporan User dengan screenshot tampilan mobile `/` dashboard)

## Latar Belakang

User kirim screenshot tampilan mobile halaman Dashboard. PM investigasi kode dan menemukan akar masalahnya ada
di `templates/base.html` — **dipakai di SEMUA halaman** (Dashboard, Portfolio, Advisor, Risk, Market
Intelligence, Watchlist, Profile), jadi perbaikan di sini otomatis berlaku sitewide, bukan cuma satu halaman.

**Masalah konkret (`templates/base.html` baris ~252-333):**
- `<aside id="sidebar">` didesain sebagai sidebar collapsible untuk desktop (`w-full md:w-72`). Di mobile
  (`< 768px`), sidebar ini TIDAK berubah jadi drawer tersembunyi — dia jadi blok full-width yang stack di ATAS
  konten halaman.
- Widget "SERVER ONLINE" (`#sidebar-footer-widget`, baris 318-324) dan tombol "Sign Out" (baris 326-330) ada DI
  LUAR elemen `#nav-menu` yang di-toggle oleh tombol hamburger (baris 271). Akibatnya, di mobile kedua elemen
  ini SELALU tampil permanen sebelum konten utama — bukan tersembunyi dalam menu seperti nav links lainnya.
  Ini membuang ruang layar mobile yang berharga.
- Tombol hamburger (baris 271-273) saat ini cuma toggle `#nav-menu` (daftar link navigasi) — tidak mencakup
  status server & sign out dalam drawer yang sama.

User juga minta audit mobile yang lebih luas, bukan cuma 2 poin di atas — karena `base.html` sitewide, dan ada
kemungkinan halaman lain (terutama header custom di `index.html` baris 542-572 yang menampilkan IHSG/Regime/
Market Health/tombol AI Assistant) juga punya isu serupa di layar kecil.

## Relasi dengan Task Lain

- **W-V14.1** (AI Advisor UI/UX) sedang/akan mengerjakan audit mobile SPESIFIK untuk `/advisor`
  (`templates/advisor_dashboard.html`). Task ini (W-V16) scope-nya BEDA: `base.html` (sidebar/header sitewide)
  dan halaman-halaman lain di luar `/advisor`. **Koordinasikan** — kalau W-V14.1 sudah/sedang menyentuh bagian
  sidebar yang sama di `/advisor`, jangan duplikasi kerjaan atau bikin perubahan yang saling menimpa. Kalau ada
  konflik jadwal, laporkan ke PM.
- Perubahan di `base.html` HARUS tetap konsisten dengan tema dark glassmorphism yang sudah ada di semua halaman
  — jangan redesign ulang, cuma perbaiki perilaku responsif & pengelompokan elemen.

## Scope Pekerjaan

### A. Perbaikan Spesifik (wajib, sudah diverifikasi lewat kode)

1. **"SERVER ONLINE" jadi indikator ringkas di mobile** — ganti card besar dengan teks jadi cukup ikon/titik
   status kecil (dengan `title`/tooltip "Server Online" untuk aksesibilitas), ditaruh di area header dekat
   hamburger, BUKAN card berdiri sendiri yang makan baris penuh.
2. **"Sign Out" pindah ke dalam menu mobile** — pindahkan elemen ini ke DALAM `#nav-menu` (atau drawer yang
   sama dengan nav links), supaya cuma muncul saat hamburger dibuka, bukan selalu tampil.
3. **Perluas logic toggle hamburger** — satu tombol hamburger membuka SATU drawer yang berisi nav links +
   status server (ringkas) + sign out, bukan elemen-elemen terpisah dengan visibilitas yang tidak konsisten.
4. Pastikan perubahan ini TIDAK mengubah perilaku desktop (`md:` breakpoint ke atas) — sidebar desktop yang
   sudah bagus (collapsible, dengan toggle button) jangan disentuh strukturnya.

### B. Audit Mobile Sitewide (eksploratif, laporkan temuan + perbaiki yang low-risk)

1. Cek tiap halaman yang pakai `base.html` (Dashboard `/`, `/portfolio`, `/advisor`, `/risk`,
   `/market-intelligence`, `/watchlist`, `/profile`) di viewport mobile (≤ 390px lebar, standar iPhone).
2. Fokus ke: header custom per-halaman (misal `index.html` baris 542-572 — bar IHSG/Regime/Market
   Health/tombol AI Assistant, cek apakah `flex-wrap` yang ada sekarang cukup rapi atau perlu disusun ulang di
   mobile), ukuran tap target tombol, grid card yang mungkin terlalu sempit/padat di layar kecil, dan overflow
   horizontal yang tidak sengaja.
3. Untuk temuan yang **low-risk & jelas** (spacing, wrap, ukuran font, padding) — perbaiki langsung.
4. Untuk temuan yang **butuh keputusan desain** (layout ulang besar, komponen baru) — JANGAN dieksekusi
   sepihak, laporkan ke PM sebagai catatan untuk tim design profesional yang akan bergabung (selaras dengan
   Design Handoff Package di W-V14.1).

## Batasan Keras (Non-Negotiable)

- **Track A tetap kosong**: `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`,
  `modules/market_regime.py` — TIDAK BOLEH berubah (task ini murni frontend template).
- **Tidak mengubah perilaku/layout desktop** — semua perubahan discope ke breakpoint mobile (`max-width: 767px`
  / di bawah `md:`).
- **Tidak redesign visual** — pertahankan tema dark glassmorphism yang sudah konsisten di semua halaman.
- **Koordinasi dengan W-V14.1** wajib kalau ada overlap area kerja (lihat bagian "Relasi dengan Task Lain").

## Definition of Done / Checklist

- [ ] "SERVER ONLINE" tampil sebagai indikator ringkas (ikon/titik) di mobile, bukan card teks penuh
- [ ] "Sign Out" hanya muncul di dalam drawer/menu mobile (setelah hamburger dibuka), tidak permanen di layar
- [ ] Satu tombol hamburger mengontrol satu drawer terpadu (nav + status + sign out)
- [ ] Perilaku desktop (`md:` ke atas) tidak berubah — diverifikasi dengan screenshot before/after desktop
- [ ] Audit Bagian B selesai untuk semua halaman yang pakai `base.html`, dengan laporan temuan (low-risk yang diperbaiki vs yang perlu keputusan desain, dilaporkan ke PM)
- [ ] Screenshot before/after mobile untuk minimal Dashboard, Portfolio, dan 1 halaman lain yang ada temuan
- [ ] `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py` — **tidak berubah**
- [ ] Tidak ada konflik/duplikasi kerja dengan W-V14.1 (dikonfirmasi di response)
- [ ] `git status` bersih di branch kerja
- [ ] `pytest tests/ -v` semua pass (perubahan murni template, pastikan tidak ada regresi test existing)
- [ ] Response ditulis di `docs/tasks/responses/2026-08-20-wv16-mobile-header-sidebar-audit-response.md`, menyertakan raw output `git log --oneline`, `git status`, `git diff --stat`, Track A diff kosong, `pytest -v`, dan screenshot before/after
- [ ] Response **TIDAK BOLEH** menulis "APPROVED" — siap diverifikasi secara independen oleh PM
