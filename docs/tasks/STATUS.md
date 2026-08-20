# Status Task — Ringkasan Aktif

> Team IDEA: cek file ini dulu sebelum mulai sesi kerja baru di Antigravity.

> ⚠️ **WAJIB SYNC DULU (2026-08-20)**: PM mendeteksi repo lokal Team IDEA dan `main` di GitHub tidak sinkron.
> Lokal Team IDEA sudah menandai W-V13 s/d W-V13.5 sebagai `APPROVED` (menutup status "MENUNGGU VERIFIKASI PM"
> di tabel bawah), tapi perubahan itu belum pernah di-`push`. Sebaliknya, task **W-V14** & **W-V14.1** baru saja
> di-merge ke `main` dan belum ada di repo lokal manapun. Sebelum mulai kerja apa pun:
> 1. `git pull origin main` — ambil W-V14/W-V14.1 dan histori terbaru.
> 2. `git push origin main` — kirim balik status approval W-V13.x yang sudah update di lokal (setelah dipastikan
>    tidak konflik dengan histori di atas).
> 3. Verifikasi `git log --oneline -5` di lokal sama dengan `git log --oneline -5` di GitHub `main` sebelum lanjut.
> GitHub `main` adalah single source of truth — jangan kerjakan task baru dari state lokal yang belum tersinkron.

## Task Aktif

| Task | File | Status | Prioritas |
|---|---|---|---|
| W-V13 s/d W-V13.5 — menunggu verifikasi independen PM (lihat tabel di bawah) | [responses/](responses/) | `MENUNGGU VERIFIKASI PM` | - |
| W-V14 (P1) — AI Advisor: Konektivitas Penuh ke Portfolio | [pm/2026-08-19-wv14-ai-advisor-portfolio-connectivity.md](pm/2026-08-19-wv14-ai-advisor-portfolio-connectivity.md) | `BELUM DIKERJAKAN` | TINGGI |
| W-V14.1 (P2) — AI Advisor: Perbaikan UI/UX & Design Handoff | [pm/2026-08-19-wv14.1-ai-advisor-uiux-redesign.md](pm/2026-08-19-wv14.1-ai-advisor-uiux-redesign.md) | `BELUM DIKERJAKAN` | SEDANG |
| W-V15 (P1) — Macro Economic Context Layer (BI Rate, Inflasi, Kurs) — Fase 1 dari epic Net Worth Intelligence | [pm/2026-08-20-wv15-macro-economic-context-layer.md](pm/2026-08-20-wv15-macro-economic-context-layer.md) | `BELUM DIKERJAKAN` | TINGGI |

## Task Selesai

| Task | File | Status |
|---|---|---|
| W-V10 Portfolio Core — kembalikan Track A ke baseline | [pm/2026-08-15-wv10-round3-blocked.md](pm/2026-08-15-wv10-round3-blocked.md) | `APPROVED` |
| W-V10.5 — Transaction & P&L Engine | [pm/2026-08-16-wv10.5-transaction-pnl-engine.md](pm/2026-08-16-wv10.5-transaction-pnl-engine.md) | `APPROVED` (2026-08-16, verifikasi independen PM) |
| W-V11 — Multi-Account & Data Import | [pm/2026-08-16-wv11-multi-account-import.md](pm/2026-08-16-wv11-multi-account-import.md) | `APPROVED` (2026-08-16, verifikasi independen PM — 41 tests, Track A kosong) |
| W-V11.5 — AI Portfolio Advisor | [pm/2026-08-16-wv11.5-ai-advisor.md](pm/2026-08-16-wv11.5-ai-advisor.md) | `APPROVED` (2026-08-16, verifikasi independen PM — 47 tests, Track A kosong) |
| W-V12 — Risk Management & Stress Testing | [pm/2026-08-16-wv12-risk-management.md](pm/2026-08-16-wv12-risk-management.md) | `APPROVED` (2026-08-16, verifikasi independen PM — 53 tests, Track A kosong) |
| W-V12.1 — Integrasi Navigasi & Konsistensi Visual | [pm/2026-08-16-wv12.1-nav-integration-fix.md](pm/2026-08-16-wv12.1-nav-integration-fix.md) | `APPROVED` (2026-08-16, verifikasi independen PM — commit cff3357, 53 tests) |
| W-V12.2 — Migrasi Portfolio Management ke Sistem W-V10 | [pm/2026-08-16-wv12.2-portfolio-page-migration.md](pm/2026-08-16-wv12.2-portfolio-page-migration.md) | `APPROVED` (commit 1dc8056, 58 tests) |
| W-V12.3 — Live Price Refresh, Edit/Lot Input, dan Migrasi Data Nyata | [pm/2026-08-16-wv12.3-portfolio-live-price-and-ux-fixes.md](pm/2026-08-16-wv12.3-portfolio-live-price-and-ux-fixes.md) | `APPROVED` (2026-08-16, commit 94bc5c9 — 62 tests, live DB migration verified) |
| W-V13 (P1) — Instant Search, Export CSV Transaksi, TWR/XIRR | [responses/2026-08-18-wv13-instant-search-export-twr-xirr-response.md](responses/2026-08-18-wv13-instant-search-export-twr-xirr-response.md) | `MENUNGGU VERIFIKASI PM` (2026-08-18, commit `099171a` — 87 tests passed, Track A kosong; tag Blue Chip/Small Cap/High Yield di-skip, dilaporkan ke W-V13.2) |
| W-V13.1 (P2) — Target Allocation & Rebalancing Simulator, Risk Widget di Portfolio | [responses/2026-08-18-wv13.1-rebalancing-simulator-risk-widget-response.md](responses/2026-08-18-wv13.1-rebalancing-simulator-risk-widget-response.md) | `MENUNGGU VERIFIKASI PM` (2026-08-18, commit `c957aae` — 92 tests passed, Track A kosong; reuse engine risk W-V12, tanpa duplikasi logic) |
| W-V13.2 (P3) — Dividend/Income Calendar & Annual Tax/Cost Breakdown | [responses/2026-08-18-wv13.2-dividend-calendar-tax-breakdown-response.md](responses/2026-08-18-wv13.2-dividend-calendar-tax-breakdown-response.md) | `MENUNGGU VERIFIKASI PM` (2026-08-18, commit `72b532b` — 96 tests passed, Track A kosong; riset kelayakan data dividen yfinance IDX = LAYAK) |
| W-V13.5 (KRITIS) — Perbaiki Silent Demo Session Fallback (data user tercampur dengan demo) | [responses/2026-08-18-wv13.5-silent-demo-session-fallback-fix-response.md](responses/2026-08-18-wv13.5-silent-demo-session-fallback-fix-response.md) | `MENUNGGU VERIFIKASI PM` (2026-08-18, commit `402ab0e` — 100 tests passed, Track A kosong; root cause: field mismatch `session['user']` vs `session['user_id']` di route `/risk` & `/advisor`) |
| W-V13.3 (SEDANG) — UI "Tambah Akun" dengan Nama Kustom | [responses/2026-08-18-wv13.3-add-account-custom-name-ui-response.md](responses/2026-08-18-wv13.3-add-account-custom-name-ui-response.md) | `MENUNGGU VERIFIKASI PM` (2026-08-18, commit `bb87329` — 103 tests passed, Track A kosong) |
| W-V13.4 (TINGGI) — Perbaiki Skor Risiko Palsu (Field Mismatch) & Sector Concentration Non-Equity | [responses/2026-08-18-wv13.4-risk-score-field-mismatch-sector-fix-response.md](responses/2026-08-18-wv13.4-risk-score-field-mismatch-sector-fix-response.md) | `MENUNGGU VERIFIKASI PM` (2026-08-18, commit `f298e61` — 106 tests passed, Track A kosong) |

## Roadmap Besar (untuk konteks, lihat PDF terkait untuk detail lengkap)

| Fase | Status |
|---|---|
| Track A (V8.2 Market Score, V8.5 Relative Strength, V9 Smart Watchlist) | Selesai & terverifikasi |
| W-V10 Portfolio Core | `APPROVED` |
| W-V10.5 Transaction & P&L Engine | `APPROVED` |
| W-V11 Multi-Account & Import | `APPROVED` |
| W-V11.5 AI Portfolio Advisor | `APPROVED` |
| W-V12 Risk Management & Stress Testing | `APPROVED` |
| W-V12.1 Nav Integration & Visual Fix | `APPROVED` |
| W-V12.2 Portfolio Page Migration | `APPROVED` |
| W-V12.3 Live Price Refresh, Edit/Lot Input, Migrasi Data Nyata | `APPROVED` — 62 tests passed, live DB migrated |
| W-V13 Instant Search, Export CSV, TWR/XIRR | `MENUNGGU VERIFIKASI PM` — 87 tests passed |
| W-V13.1 Rebalancing Simulator & Risk Widget | `MENUNGGU VERIFIKASI PM` — 92 tests passed |
| W-V13.2 Dividend Calendar & Tax Breakdown | `MENUNGGU VERIFIKASI PM` — 96 tests passed |
| W-V13.3 Add Account Custom Name UI | `MENUNGGU VERIFIKASI PM` — 103 tests passed |
| W-V13.4 Risk Score Field Mismatch & Sector Fix | `MENUNGGU VERIFIKASI PM` — 106 tests passed |
| W-V13.5 Silent Demo Session Fallback Fix (KRITIS) | `MENUNGGU VERIFIKASI PM` — 100 tests passed |
| W-V14 AI Advisor Portfolio Connectivity | `BELUM DIKERJAKAN` |
| W-V14.1 AI Advisor UI/UX & Design Handoff | `BELUM DIKERJAKAN` |
| W-V15 Macro Economic Context Layer (Fase 1 — Net Worth Intelligence) | `BELUM DIKERJAKAN` |
| W-V15.x+ (Fase 2: Kategori Aset Tidak Bergerak; Fase 3: Liabilities/Beban & Future Value) | Backlog — menyusul setelah W-V15 |

## Riwayat Singkat

- 2026-08-15: Ronde 3 verifikasi W-V10 menemukan laporan ronde 2 tidak akurat. Status diubah ke `BLOCKED`.
- 2026-08-16 (pagi): Team IDEA fix W-V10, verifikasi independen PM terbukti benar. Status `APPROVED`.
- 2026-08-16 (siang): Team IDEA selesai W-V10.5. PM verifikasi independen: git diff Track A kosong, 36 tests passed, semua klaim akurat. Status `APPROVED`. W-V11 dibuka.
- 2026-08-16 (sore): Team IDEA selesai W-V11. PM verifikasi independen: git diff Track A kosong, 41 tests passed, semua klaim akurat. Status `APPROVED`. W-V11.5 dibuka.
- 2026-08-16 (petang): Team IDEA selesai W-V11.5 (AI Advisor). PM verifikasi independen: git diff Track A kosong, 47 tests passed, semua klaim akurat. Status `APPROVED`. W-V12 dibuka.
- 2026-08-16 (malam): Team IDEA submit W-V12 (Risk Management). Response awal melanggar format wajib (tanpa raw output) → `NEEDS_REVISION`. Setelah resubmit dengan format benar, PM verifikasi ulang independen: commit, git status, Track A diff kosong cocok. Status `APPROVED`.
- 2026-08-16 (malam, lanjutan): User cek langsung web app, lapor tidak terlihat perubahan visual. PM investigasi: `/advisor` dan `/risk` BENAR ada & berfungsi, tapi tidak ditautkan di sidebar navigasi, dan `/risk` pakai tema visual berbeda dari sisa aplikasi. Dibuka W-V12.1 (prioritas tinggi).
- 2026-08-16 (malam, lanjutan 2): Team IDEA selesai W-V12.1 — sidebar link ditambahkan, tema `/risk` disamakan dark glassmorphism, version badge diupdate ke 12.0. PM verifikasi independen: commit cff3357, Track A diff kosong, 53 tests passed, git diff --stat cocok klaim. Status `APPROVED`.
- 2026-08-16 (malam, lanjutan 3): User tanya relasi AI Advisor/Risk Management dengan Watchlist. PM investigasi kode: keduanya baca dari Portfolio (accounts/holdings W-V10), BUKAN dari Watchlist. User lalu laporkan bug di `/portfolio`: tidak bisa jual/hapus aset, PnL selalu Rp 0. PM investigasi dan temukan 3 akar masalah: field-name mismatch backend/frontend, tombol jual tidak pernah dipasang, dan `/portfolio` masih pakai sistem lama terpisah dari W-V10. User pilih migrasi penuh — dibuka W-V12.2.
- 2026-08-16 (malam, lanjutan 4): Team IDEA selesai W-V12.2 — migrasi data legacy (dengan backup `.bak`, idempotent, TERBUKTI BENAR di unit test), rewire penuh `/portfolio` ke `/api/portfolio/v10/*`, tombol Sell/Buy berfungsi via transaksi SELL/BUY, endpoint legacy ditandai deprecated. Status `APPROVED`.
- 2026-08-16 (malam, lanjutan 5): User cek `/portfolio` sendiri, kirim screenshot — sidebar & tema OK, TAPI hanya 1 aset ("DEWA") yang muncul (bukan seluruh portofolio lama), harga pasar = harga beli terus (PnL selalu 0%), tidak ada tombol Edit, Add Asset di posisi kurang pas, dan input quantity belum dalam satuan Lot. PM investigasi lebih lanjut: query langsung ke `data/users.db` membuktikan `migrate_legacy_portfolio()` dari W-V12.2 TERNYATA BELUM PERNAH benar-benar dijalankan ke database live (cuma terbukti benar di unit test dengan data sintetis). Dibuka W-V12.3.
- 2026-08-16 (malam, lanjutan 6): Team IDEA selesai W-V12.3 — migrasi dijalankan ke database live `data/users.db` (10 aset terkonfirmasi via SQL query mentah), live price refresh engine dibangun (`price_refresh.py` via yfinance & accrued formula), tombol Edit posisi ditambahkan di UI & backend endpoint `/api/portfolio/v10/holdings/edit`, input Lot untuk saham IDX dengan auto-konversi ke lembar, tombol Add Asset dipindahkan ke header Multi-Asset Inventory card. Commit `94bc5c9`, 62 tests passed (100%). Status `APPROVED`.
- 2026-08-18: Team IDEA submit W-V13 (P1) — Instant Search & filter Loss-Making di tabel holdings, Export CSV riwayat transaksi (UTF-8 BOM), metrik TWR/XIRR baru (`modules/performance/return_metrics.py`, Newton-Raphson + Bisection solver) dengan endpoint `/api/portfolio/v10/returns`. Tag Blue Chip/Small Cap/High Yield di-skip karena data market cap tier/yield belum terunifikasi lintas kelas aset. Commit `099171a`, 87 tests passed, Track A kosong. Status `MENUNGGU VERIFIKASI PM`.
- 2026-08-18 (lanjutan): Team IDEA submit W-V13.1 (P2) — Widget Risk Snapshot di halaman Portfolio (reuse endpoint `/api/risk/var` & `/api/risk/alerts`, tanpa duplikasi logic), Target Allocation & Rebalancing Simulator baru (`modules/portfolio_core/rebalancer.py`, tabel `target_allocations`, simulasi indikatif SELL_REDUCE/BUY_ALLOCATE tanpa eksekusi otomatis). Commit `c957aae`, 92 tests passed, Track A kosong. Status `MENUNGGU VERIFIKASI PM`.
- 2026-08-18 (lanjutan 2): Team IDEA submit W-V13.2 (P3) — Riset kelayakan data dividen yfinance untuk 8 saham IDX besar dinyatakan LAYAK (17-48 titik data historis per emiten), lalu dibangun Dividend/Income Calendar (kupon sukuk/deposito + proyeksi dividen saham berlabel "Estimasi") dan Annual Tax & Cost Breakdown dengan disclaimer pajak mencolok. Commit `72b532b`, 96 tests passed, Track A kosong. Status `MENUNGGU VERIFIKASI PM`.
- 2026-08-18 (lanjutan 3): Team IDEA submit W-V13.5 (KRITIS) — bug data user tercampur dengan demo. Audit `data/users.db` membuktikan tidak ada transaksi user yang tersasar ke akun demo secara langsung; akar masalah sebenarnya adalah endpoint `/risk` & `/advisor` membaca `session.get('user', {'id': 1})` alih-alih `session['user_id']`, sehingga keliru memuat portofolio legacy `user_id=1` (~Rp 608 juta) untuk semua user. Silent auto-login demo dihapus total (redirect ke `/login` atau 401 jika sesi kosong), `@login_required` ditambahkan ke seluruh route finansial, sesi persisten 30 hari dikonfigurasi. Tidak ada modifikasi data live. Commit `402ab0e`, 100 tests passed, Track A kosong. Status `MENUNGGU VERIFIKASI PM`.
- 2026-08-18 (lanjutan 4): Team IDEA submit W-V13.3 (SEDANG) — UI "Tambah Akun" dengan nama kustom (modal baru, tipe akun EQUITY_BROKER/BANK_DEPOSIT/CRYPTO_EXCHANGE/PHYSICAL_ASSET), badge nama akun ditampilkan di tabel holdings & riwayat transaksi untuk memudahkan pembedaan multi-akun. Commit `bb87329`, 103 tests passed, Track A kosong. Status `MENUNGGU VERIFIKASI PM`.
- 2026-08-18 (lanjutan 5): Team IDEA submit W-V13.4 (TINGGI) — perbaikan skor risiko palsu di `/risk` (field mismatch `overall_risk_score` → `portfolio_health_score` dengan threshold LOW/MODERATE/ELEVATED yang benar), dan pembatasan scope sector concentration hanya untuk aset EQUITY (mencegah false alarm dari deposito/valas/sukuk non-saham). Commit `f298e61`, 106 tests passed, Track A kosong. Status `MENUNGGU VERIFIKASI PM`.
- 2026-08-18 (sinkronisasi dokumen): `STATUS.md` disinkronkan — sebelumnya cuma tercatat sampai W-V12.3 meski 6 task tambahan (W-V13 s/d W-V13.5) sudah dikerjakan & didokumentasikan di `docs/tasks/responses/`. Catatan: seluruh task W-V13.x berstatus `MENUNGGU VERIFIKASI PM`, BUKAN `APPROVED` — setiap file response secara eksplisit menyatakan tidak boleh menulis "APPROVED" sebelum diverifikasi independen oleh PM.
- 2026-08-19: User minta peningkatan halaman AI Advisor (`/advisor`), fokus (1) pastikan seluruh fungsi terkoneksi dengan Portfolio, dan (2) perbaikan UI/UX untuk persiapan kolaborasi dengan tim design profesional yang akan bergabung. PM investigasi kode (`templates/advisor_dashboard.html`, `modules/advisor/*`, route `/advisor` & `/api/advisor/*` di `web_app.py`): data dasar sudah live dari Portfolio W-V10 (bukan dummy), TAPI Advisor berjalan sebagai modul terisolasi — tidak menyerap fitur Portfolio W-V13.x (account filter, Risk Engine W-V12 reuse, TWR/XIRR, Rebalancing Simulator, Dividend/Tax calendar), dan UX-nya (loading state, chat feedback, error handling) di bawah standar `portfolio.html`/`risk_dashboard.html`. User setuju rencana, dibuka 2 task terpisah: **W-V14** (konektivitas data/backend, prioritas TINGGI) dan **W-V14.1** (UI/UX + Design Handoff Package untuk tim design, prioritas SEDANG, disarankan branch terpisah agar tidak saling blokir dengan W-V14).
- 2026-08-19 (checkpoint): W-V14/W-V14.1 di-merge ke `main` (PR #1). PM temukan repo lokal Team IDEA tidak sinkron dengan GitHub `main` (lokal sudah `APPROVED` W-V13.x tapi belum push; W-V14/W-V14.1 belum ke-pull ke lokal) — ditambahkan banner WAJIB SYNC di atas file ini.
- 2026-08-20 (checkpoint lanjutan): User jabarkan visi produk yang lebih besar — aplikasi akan menampilkan seluruh aset seseorang di Indonesia (bergerak & tidak bergerak: bank, valas, crypto, RDN multi-institusi) secara aktual, dikontekskan dengan kondisi makro (BI rate, inflasi), murni informasional (bukan platform jual-beli), dan ke depannya ada proyeksi future value serta "beban" (biaya kepemilikan, liabilities/utang, erosi inflasi) atas aset. PM audit arsitektur: multi-akun lintas institusi SUDAH siap (accounts W-V10/W-V11), tapi data makro TIDAK ADA sama sekali di codebase, dan `PHYSICAL_ASSET` masih generik (baru dilabeli "Aset Fisik/Emas", belum ada kategori properti/kendaraan). Dipecah jadi epic 3 fase: **Fase 1 (W-V15, dibuka)** — Macro Economic Context Layer (BI rate/inflasi/kurs, riset kelayakan dulu sebelum build, mengikuti pola W-V13.2); Fase 2 — kategori aset tidak bergerak (belum dibrief); Fase 3 — liabilities/beban kepemilikan & future value projection (belum dibrief). User pilih Fase 1 duluan.
