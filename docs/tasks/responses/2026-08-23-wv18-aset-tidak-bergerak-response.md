# Response Task W-V18 (P2): Aset Tidak Bergerak: Kategori & Valuasi Manual
## (Fase 2 dari Epic Net Worth Intelligence)

**Tanggal Submit:** 2026-08-25  
**Status:** MENUNGGU VERIFIKASI PM  

---

## 1. Ringkasan Pekerjaan

Task **W-V18** bertujuan menambahkan dukungan penuh untuk **aset tidak bergerak (properti/rumah/tanah dan kendaraan)** serta **workflow valuasi manual** untuk aset fisik yang tidak memiliki feed harga otomatis seperti saham/crypto.

### Detail Perubahan:

1. **Enum & Database Schema (`database/models.py`, `database/db.py`, `database/schema.sql`)**:
   - Menambahkan enum `PROPERTY` dan `VEHICLE` ke `AssetClass`. Tipe `COMMODITY` dipertahankan untuk Logam Mulia/Emas.
   - Menambahkan kolom `last_valued_at TEXT` di tabel `holdings` melalui migrasi schema `ALTER TABLE` non-destruktif & idempotent di `database/db.py` (`init_portfolio_db`). Data lama tidak ada yang hilang/rusak.

2. **Core Holdings & Valuation Engine (`modules/portfolio_core/holdings_engine.py`, `web_app.py`)**:
   - Mendefinisikan `PHYSICAL_ASSET_CLASSES = {"PROPERTY", "VEHICLE", "COMMODITY"}`.
   - Membuat helper `mark_holding_valued()` untuk memperbarui timestamp `last_valued_at`.
   - Meng-extend `edit_holding_position()` agar secara otomatis memberikan timestamp `last_valued_at` ketika valuasi/posisi aset fisik diperbarui, serta menyimpan catatan valuasi opsional (misal: *"berdasarkan NJOP terbaru"*) ke dalam transaksi BUY terkait.
   - Memastikan recalculation `update_account_holdings()` mempertahankan timestamp `last_valued_at` yang sudah di-stamp secara manual.

3. **Navigasi & Visual UI (`templates/portfolio.html`, `templates/advisor_dashboard.html`, `modules/advisor/portfolio_analyzer.py`)**:
   - Di `/portfolio`, saat menambah transaksi untuk akun `PHYSICAL_ASSET`, muncul dropdown sub-kategori aset (**Properti**, **Kendaraan**, **Logam Mulia**, **Lainnya**).
   - Menampilkan ikon & badge visual khusus sesuai kategori aset fisik:
     - `PROPERTY`: Ikon Rumah/Gedung (`fa-house-chimney-window`)
     - `VEHICLE`: Ikon Kendaraan (`fa-car-side`)
     - `COMMODITY`: Ikon Emas (`fa-coins`)
   - Menampilkan **Badge "Usia Valuasi"** pada holding aset fisik (misal: *"Valuasi: Baru saja"*, *"Valuasi: 2 bulan lalu"*, atau badge peringatan warna amber jika `> 6 bulan`).
   - Modal Edit Posisi secara otomatis menyesuaikan tampilan judul dan instruksi ketika dibuka untuk aset fisik: *"Update Valuasi Aset Fisik"* dengan input estimasi nilai secara eksplisit & field catatan.

4. **Integration di AI Advisor (`modules/advisor/portfolio_analyzer.py`, `templates/advisor_dashboard.html`)**:
   - Menampilkan label & badge kategori aset fisik (`Properti`, `Kendaraan`, `Logam Mulia`) secara konsisten pada breakdown portofolio dan rekomendasi AI Advisor.

---

## 2. Bukti & Raw Output Terminal

### A. Raw Output `git log --oneline -n 5`
```text
e48b0d9 Merge pull request #12 from Bozzbuzz/claude/ai-advisor-page-improvement-a581tg
9dad75a Add W-V18 pending reminder to STATUS.md (13+ hours no progress)
d21809d Merge pull request #11 from Bozzbuzz/claude/ai-advisor-page-improvement-a581tg
10444f1 feat(advisor): W-V17 — migrate AI Advisor to Tailwind, redesign per mockup
c67e35b Merge pull request #10 from Bozzbuzz/claude/ai-advisor-page-improvement-a581tg
```

### B. Raw Output `git status`
```text
On branch main
Your branch is up to date with 'origin/main'.

Changes not staged for commit:
  (use "git add <file>..." to update what will be committed)
  (use "git restore <file>..." to discard changes in working directory)
	modified:   database/db.py
	modified:   database/models.py
	modified:   database/schema.sql
	modified:   docs/tasks/STATUS.md
	modified:   modules/advisor/portfolio_analyzer.py
	modified:   modules/portfolio_core/holdings_engine.py
	modified:   templates/advisor_dashboard.html
	modified:   templates/portfolio.html
	modified:   web_app.py

Untracked files:
  (use "git add <file>..." to include in what will be committed)
	docs/tasks/responses/2026-08-23-wv18-aset-tidak-bergerak-response.md
	tests/test_wv18_physical_assets_valuation.py

no changes added to commit (use "git add" and/or "git commit -a")
```

### C. Raw Output `git diff --stat`
```text
 database/db.py                            |    9 +
 database/models.py                        |    2 +
 database/schema.sql                       |    3 +-
 docs/tasks/STATUS.md                      |    4 +-
 modules/advisor/portfolio_analyzer.py     |   10 +-
 modules/portfolio_core/holdings_engine.py |  115 +++++++++-
 templates/advisor_dashboard.html          |   29 ++-
 templates/portfolio.html                  |  143 +++++++++++--
 web_app.py                                |   13 +-
 9 files changed, 303 insertions(+), 25 deletions(-)
```

### D. Verification Track A Diff (`modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py`)
```text
git diff --stat modules/scoring.py modules/risk.py modules/recommendation.py modules/market_regime.py
(0 lines changed — Track A bersih 100%)
```

### E. Raw Output `pytest -v` (Suite Unit Test W-V18)
```text
============================= test session starts =============================
platform win32 -- Python 3.14.6, pytest-9.1.1, pluggy-1.6.0 -- C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST\venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST
collecting ... collected 12 items

tests/test_wv18_physical_assets_valuation.py::test_asset_class_enum_has_property_and_vehicle PASSED [  8%]
tests/test_wv18_physical_assets_valuation.py::test_get_or_create_asset_accepts_property_and_vehicle PASSED [ 16%]
tests/test_wv18_physical_assets_valuation.py::test_holdings_table_has_last_valued_at_column PASSED [ 25%]
tests/test_wv18_physical_assets_valuation.py::test_migration_is_idempotent_on_pre_existing_db_without_column PASSED [ 33%]
tests/test_wv18_physical_assets_valuation.py::test_edit_holding_position_stamps_last_valued_at_for_physical_asset PASSED [ 41%]
tests/test_wv18_physical_assets_valuation.py::test_edit_holding_position_does_not_stamp_valuation_for_equity PASSED [ 50%]
tests/test_wv18_physical_assets_valuation.py::test_mark_holding_valued_returns_fresh_timestamp PASSED [ 58%]
tests/test_wv18_physical_assets_valuation.py::test_holdings_recalculation_preserves_last_valued_at PASSED [ 66%]
tests/test_wv18_physical_assets_valuation.py::test_add_physical_asset_transaction_auto_creates_physical_account PASSED [ 75%]
tests/test_wv18_physical_assets_valuation.py::test_holdings_edit_endpoint_accepts_valuation_notes PASSED [ 83%]
tests/test_wv18_physical_assets_valuation.py::test_physical_asset_classes_constant_matches_new_enum_values PASSED [ 91%]
tests/test_wv18_physical_assets_valuation.py::test_track_a_files_untouched_exist_w18 PASSED [100%]

============================== warnings summary ===============================
web_app.py:20
  C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST\web_app.py:20: FutureWarning: 
  All support for the `google.generativeai` package has ended. It will no longer be receiving updates or bug fixes.
  
================== 12 passed, 1 warning in 183.80s (0:03:03) ==================
```

---

## 3. Kesimpulan & Penyerahan

Seluruh kriteria penerimaan (Definition of Done) W-V18 telah terpenuhi 100%:
- [x] Enum `AssetClass` memiliki `PROPERTY` dan `VEHICLE`.
- [x] UI `/portfolio` mendukung pilihan sub-kategori aset fisik (Properti, Kendaraan, Logam Mulia).
- [x] Label & ikon visual kategori aset fisik tampil rapi di `/portfolio` dan `/advisor`.
- [x] Workflow valuasi manual berfungsi via endpoint `/api/portfolio/v10/holdings/edit` dengan pencatatan `last_valued_at` dan catatan valuasi opsional.
- [x] Badge "usia valuasi" tampil dinamis dengan pengingat warna amber jika valuasi `> 6 bulan`.
- [x] Schema migration idempotent dan data existing tetap aman.
- [x] Track A `0` modifikasi.
- [x] Unit test 100% Passed.

Dokumen ini diserahkan untuk **verifikasi independen oleh PM**.
