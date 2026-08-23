# Task: W-V18 (P2) — Aset Tidak Bergerak: Kategori & Valuasi Manual
## (Fase 2 dari Epic "Net Worth Intelligence")

Tanggal dibuka: 2026-08-23
Prioritas: SEDANG — **KERJAKAN SETELAH W-V17 (AI Advisor Redesign) SELESAI & APPROVED**, jangan paralel.
Dibuka oleh: PM (lanjutan rencana besar yang sudah disetujui User — lihat riwayat W-V15)

## Konteks: Kenapa Task Ini Ada

Ini **Fase 2** dari epic besar "Net Worth Intelligence" yang sudah dijelaskan User sebelumnya: aplikasi ini
akan menampilkan SELURUH aset seseorang di Indonesia — bergerak maupun **tidak bergerak** — secara aktual,
bukan cuma portofolio saham/investasi.

- **Fase 1 (W-V15, sudah `APPROVED`)**: Macro Economic Context Layer (BI Rate, Inflasi, Kurs) — selesai.
- **Fase 2 (task ini, W-V18)**: Kategori Aset Tidak Bergerak & Valuasi Manual.
- **Fase 3 (belum dibrief, menyusul)**: Liabilities/Beban Kepemilikan & Future Value Projection.

## Latar Belakang Teknis

PM audit kode: tipe akun `PHYSICAL_ASSET` sudah ada di `database/models.py` (`AccountType.PHYSICAL_ASSET`) dan
dipakai di beberapa tempat (`modules/advisor/portfolio_analyzer.py`, seluruh `modules/risk_management/*`),
TAPI di UI (`templates/portfolio.html` baris ~1002) cuma dilabeli generik **"Aset Fisik / Emas"** — satu
kotak untuk semua jenis aset fisik. Holding aktualnya (misal emas) dicatat lewat tabel `assets` dengan
`asset_class` — tapi `AssetClass` enum (`database/models.py`) cuma punya `EQUITY, CRYPTO, FOREX, DEPOSIT,
COMMODITY` — **tidak ada kategori untuk properti (rumah/tanah) atau kendaraan**. `COMMODITY` cukup pas untuk
emas/logam mulia, tapi properti dan kendaraan tidak punya tempat yang semantically benar.

Berbeda dari saham/crypto yang harganya live via `yfinance`, aset tidak bergerak **tidak punya feed harga
otomatis** — nilainya harus di-update manual oleh user secara berkala (misal tiap 6-12 bulan berdasarkan
estimasi pasar).

## Scope Pekerjaan

### A. Kategori Aset Baru

1. Tambah nilai baru ke `AssetClass` enum (`database/models.py`): `PROPERTY` (properti/tanah/rumah) dan
   `VEHICLE` (kendaraan). `COMMODITY` tetap dipakai untuk emas/logam mulia — TIDAK perlu enum baru untuk itu.
2. Update `templates/portfolio.html`: saat user pilih account type `PHYSICAL_ASSET`, tambahkan dropdown
   sub-kategori aset: **Properti**, **Kendaraan**, **Logam Mulia**, **Lainnya** — yang menentukan `asset_class`
   dari holding yang dibuat (bukan account_type-nya, account_type tetap `PHYSICAL_ASSET`).
3. Update badge/label tampilan holdings di `/portfolio` dan `/advisor` supaya menampilkan kategori aset fisik
   ini dengan jelas (ikon berbeda per kategori: rumah, mobil, emas, kotak generik).

### B. Workflow Valuasi Manual

1. Karena tidak ada harga live, buat mekanisme update nilai manual: reuse/extend endpoint
   `/api/portfolio/v10/holdings/edit` yang SUDAH ADA (dari W-V12.3) — pastikan bisa dipakai untuk update nilai
   estimasi aset fisik, dengan field tambahan `last_valued_at` (timestamp kapan terakhir di-update).
2. Tampilkan **badge "usia valuasi"** di kartu holding aset fisik: misal "Valuasi terakhir: 8 bulan lalu" —
   kalau lebih dari 6 bulan, tampilkan warna amber/warning sebagai pengingat halus untuk update (BUKAN
   notifikasi push/email, cukup visual di halaman).
3. Modal/form update valuasi HARUS minta user isi nilai estimasi baru secara eksplisit (jangan auto-generate
   angka) — sertakan field catatan opsional (misal "berdasarkan NJOP terbaru" / "estimasi showroom").

## Batasan Keras (Non-Negotiable)

- **Track A tetap kosong**: `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`,
  `modules/market_regime.py` — TIDAK BOLEH berubah.
- **`modules/risk_management/*` (var_engine.py, stress_scenarios.py, risk_attribution.py) — asumsi
  shock/volatility per kategori BOLEH disesuaikan sebagai perbaikan (opsional/nice-to-have) TAPI kalau tidak
  sempat, pertahankan asumsi blended `PHYSICAL_ASSET` yang sudah ada apa adanya — jangan setengah-jalan
  (jangan ubah sebagian kategori doang lalu sisanya rusak).**
- **Skema database**: tambah kolom lewat `ALTER TABLE` yang aman (idempotent, tidak menghapus data), ikuti pola
  migrasi non-destruktif seperti task-task sebelumnya (W-V12.2, W-V15).
- **Tidak mengubah data live** saat testing — database terisolasi/fixtures, TIDAK PERNAH langsung ke
  `data/users.db` produksi tanpa migrasi yang sudah diverifikasi test dulu.
- Fase 3 (liabilities/utang, future value projection) **BUKAN scope task ini** — jangan mulai duluan, itu
  perlu diskusi skema terpisah dengan PM.

## Definition of Done / Checklist

- [ ] `AssetClass` enum punya `PROPERTY` dan `VEHICLE` baru
- [ ] UI `/portfolio` bisa pilih sub-kategori aset fisik saat menambah holding di akun `PHYSICAL_ASSET`
- [ ] Badge/ikon kategori aset fisik tampil jelas di `/portfolio` dan `/advisor`
- [ ] Workflow update valuasi manual berfungsi (via endpoint holdings/edit yang sudah ada, tambah `last_valued_at`)
- [ ] Badge "usia valuasi" tampil dan berubah warna kalau > 6 bulan
- [ ] Migrasi schema idempotent, data lama (holdings emas existing) tidak rusak/hilang
- [ ] `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py` — **tidak berubah**
- [ ] `git status` bersih di branch kerja
- [ ] `pytest tests/ -v` semua pass, plus test baru untuk kategori aset baru & workflow valuasi
- [ ] Response ditulis di `docs/tasks/responses/2026-08-23-wv18-aset-tidak-bergerak-response.md`, menyertakan raw output `git log --oneline`, `git status`, `git diff --stat`, Track A diff kosong, `pytest -v`, screenshot before/after
- [ ] Response **TIDAK BOLEH** menulis "APPROVED" — siap diverifikasi secara independen oleh PM
