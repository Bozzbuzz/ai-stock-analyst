# Response Task: W-V26 — Market Intelligence: "Live" Data yang Sebenarnya Statis/Palsu Total (Macro Dashboard & AI Alerts)

- **Task ID**: W-V26
- **Status**: `MENUNGGU VERIFIKASI PM`
- **Tanggal Pengerjaan**: 2026-09-19
- **Brief Task**: `docs/tasks/pm/2026-08-29-wv26-market-intelligence-fake-static-data.md`

---

## 1. Ringkasan Eksekutif & Akar Masalah

Berdasarkan audit fungsional mendalam PM pada Task #14, ditemukan 2 cacat integritas data kritis di halaman Market Intelligence (`/market-intelligence`):

1. **Bug #1 (Macro & Global Commodities Dashboard 100% Statis Hardcoded)**:
   - Literal Python list `macro_assets` di `modules/market_intelligence.py` (~baris 471-486) berisi 13 aset makro/komoditas (USD/IDR, GOLD, OIL WTI, COAL NEWC, NICKEL, CPO, BTC/USD, S&P 500, NASDAQ, DOW JONES, HANG SENG, NIKKEI 225, SHANGHAI) yang seluruh nilainya di-hardcode mati sejak awal project dibuat.
   - Angka-angka tersebut tidak pernah berubah (misal Emas `$2,385.40`, Minyak `$81.40`, BTC `$67,420`), sementara frontend `templates/market_intelligence.html` mengklaim subtitle *"Real-time macro analysis"*, menyesatkan user yang mengira data tersebut adalah kondisi riil pasar saat ini.

2. **Bug #2 (Live AI Alerts Mencampur 4 Alert Palsu & Timestamp Mundur Fiktif)**:
   - `modules/market_intelligence.py` (~baris 508-524) selalu menggabungkan `dynamic_alerts + fallback_alerts` tanpa syarat apa pun, dengan priority tinggi (95, 90, 85, 80) sehingga selalu mendominasi feed alert.
   - Setiap alert (termasuk alert statis) diberi label waktu mundur fiktif (`now_dt - timedelta(minutes=idx*18+7)`), menampilkan ilusi seolah-olah volume spike BBCA atau akumulasi BMRI baru saja terjadi beberapa menit lalu hari ini, padahal teks tersebut identik selamanya.

---

## 2. Pilihan Pendekatan & Solusi Implementasi

### A. Bug #1 (Macro Assets): Opsi A (Live Fetch via yfinance + Transparent Metadata Fallback)
Sesuai rekomendasi PM di brief, kami mengimplementasikan **Opsi A**:
1. **Data Pasar Aktual (Live)**:
   - Mengambil data pasar live dari `yfinance` untuk 10 simbol likuid standar: `USDIDR=X` (Kurs Rupiah), `GC=F` (Gold Futures), `CL=F` (Crude Oil WTI), `BTC-USD` (Bitcoin), `^GSPC` (S&P 500), `^IXIC` (NASDAQ), `^DJI` (Dow Jones), `^HSI` (Hang Seng), `^N225` (Nikkei 225), `000001.SS` (Shanghai Composite).
   - Menghitung harga penutupan terakhir (`last_close`), penutupan sebelumnya (`prev_close`), dan persentase perubahan dinamis (`change_pct`).
   - Memberikan penanda transparan: `"is_live": True`, `"is_static_placeholder": False`, dan `"source": "Yahoo Finance (Live)"`.
2. **Penanganan Komoditas Non-Liquid / OTC**:
   - Untuk komoditas benchmark OTC/LME yang tidak memiliki feed publik gratis di Yahoo Finance (`COAL (NEWC)`, `NICKEL`, `CPO`), data diberi label transparan secara eksplisit: `"is_live": False`, `"is_static_placeholder": True`, dan `"source": "Acuan Pasar / Estimasi"`.
3. **Resiliensi Jaringan (Offline Fallback)**:
   - Jika koneksi yfinance terputus atau diblokir lingkungan sandbox, helper `fetch_macro_assets_data()` tidak crash, melainkan mengembalikan baseline acuan dengan penanda `"is_live": False`, `"is_static_placeholder": True`, dan `"source": "Data Acuan (Offline)"`.
4. **Perbaikan UI & Header Subtitle**:
   - Subtitle halaman `templates/market_intelligence.html` diperbaiki dari klaim keliru *"Real-time macro analysis..."* menjadi *"Market analysis, sector rotation, relative strength, and institutional strength metrics."*
   - Kartu macro assets di UI dilengkapi badge status dinamis: badge hijau `LIVE` untuk data bursa aktual dan badge amber `ACUAN` untuk komoditas estimasi, dengan tooltip hover yang menampilkan sumber data asli (`source`).

### B. Bug #2 (AI Alerts): Pure Dynamic Alerts + Clean Empty State
1. **Pemisahan Total Fallback Alerts**:
   - Penggabungan tanpa syarat `fallback_alerts` ke `dynamic_alerts` **dihapus 100%**.
   - Sistem kini murni mengevaluasi sinyal teknikal harian dari pergerakan harga riil (Breakout 52-week, Lonjakan Volume, Foreign Flow institusi, Golden Cross EMA20/50, RSI Oversold/Overbought, High Momentum).
   - Alert riil diformat dengan waktu scan aktual (format `%H:%M WIB`) dan penanda `"is_dynamic": True`.
2. **State Kosong Informatif**:
   - Jika tidak ada sinyal teknikal yang memenuhi kriteria (misal saat libur bursa atau pasar bergerak konsolidasi tanpa lonjakan), sistem mengembalikan `ai_alerts = []` (list kosong).
   - Frontend `templates/market_intelligence.html` merender empty-state yang jelas dan elegan: ikon `fa-bell-slash` dengan pesan *"Tidak ada alert teknikal signifikan saat ini. Sinyal teknikal akan muncul otomatis saat terdeteksi lonjakan volume atau pergerakan harga signifikan."*

---

## 3. Perubahan Berkas Kode

1. **`modules/market_intelligence.py`**:
   - Mendefinisikan spesifikasi `MACRO_ASSET_SPECS` mencakup 13 instrumen global/makro lengkap dengan pemetaan ticker, formatting, rule ambang batas sentimen, dan acuan cadangan.
   - Mengimplementasikan `fetch_macro_assets_data(macro_df=None)` yang mendukung live batch download dari yfinance maupun injeksi mock DataFrame untuk keperluan automated testing.
   - Mengganti list statis `macro_assets = [...]` dengan pemanggilan `fetch_macro_assets_data()`.
   - Menghapus array `fallback_alerts` dan baris `all_raw_alerts = dynamic_alerts + fallback_alerts`. Sinyal diproses murni dari `dynamic_alerts` dengan deduplikasi dan sorting priority.
2. **`templates/market_intelligence.html`**:
   - Memperbaiki subtitle baris 15 untuk mengeliminasi klaim tidak akurat.
   - Menambahkan badge kontekstual `MARKET DATA & ACUAN` pada header container Macro Commodities.
   - Memperbarui renderer Javascript `renderMarketIntelligenceData()` untuk menampilkan badge `LIVE` vs `ACUAN` dan empty-state alert yang informatif.
3. **`tests/test_wv26_market_intelligence_fixes.py`**:
   - Menambahkan 6 unit dan integration test baru untuk memvalidasi kelayakan fungsional dan integritas Track A.

---

## 4. Hasil Pengujian Unit & Integrasi

Suite pengujian baru `tests/test_wv26_market_intelligence_fixes.py` mencakup:
1. `test_wv26_macro_assets_live_data_dynamic_mock`: Membuktikan data makro di-parse secara dinamis sesuai data provider mock (harga USD/IDR, Gold, Oil, BTC, S&P 500 berubah mengikuti input dan berstatus `is_live=True`).
2. `test_wv26_macro_assets_transparent_placeholders_for_unsupported_commodities`: Membuktikan COAL, NICKEL, dan CPO ditandai transparan dengan `is_live=False`, `is_static_placeholder=True`, dan sumber `Acuan Pasar / Estimasi`.
3. `test_wv26_macro_assets_offline_fallback_handling`: Membuktikan resiliensi offline/network failure tidak menyebabkan exception dan data ditandai aman.
4. `test_wv26_ai_alerts_no_unconditional_fallback_mixing`: Membuktikan sinyal teknikal dinamis tidak pernah dicampur dengan teks alert palsu hardcoded.
5. `test_wv26_ai_alerts_empty_state_when_no_dynamic_triggers`: Membuktikan saat tidak ada pemicu teknikal, alert menghasilkan list kosong `[]` (bukan alert fiktif).
6. `test_wv26_track_a_integrity`: Memvalidasi bahwa modul Track A tidak tersentuh (0 lines changed).

### Hasil Eksekusi Test Baru:
```
============================= test session starts =============================
platform win32 -- Python 3.14.6, pytest-9.1.1, pluggy-1.6.0 -- C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST\venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST
collecting ... collected 6 items

tests/test_wv26_market_intelligence_fixes.py::test_wv26_macro_assets_live_data_dynamic_mock PASSED [ 16%]
tests/test_wv26_market_intelligence_fixes.py::test_wv26_macro_assets_transparent_placeholders_for_unsupported_commodities PASSED [ 33%]
tests/test_wv26_market_intelligence_fixes.py::test_wv26_macro_assets_offline_fallback_handling PASSED [ 50%]
tests/test_wv26_market_intelligence_fixes.py::test_wv26_ai_alerts_no_unconditional_fallback_mixing PASSED [ 66%]
tests/test_wv26_market_intelligence_fixes.py::test_wv26_ai_alerts_empty_state_when_no_dynamic_triggers PASSED [ 83%]
tests/test_wv26_market_intelligence_fixes.py::test_wv26_track_a_integrity PASSED [100%]

============================== 6 passed in 2.70s ==============================
```

### Hasil Eksekusi Full Suite (164/164 Tests Passed):
```
164 passed, 1 warning in 109.83s (0:01:49)
```

---

## 5. Raw Output Verifikasi Independen

### A. Raw `git log -n 5 --oneline`
```
d221b02 Merge pull request #32 from Bozzbuzz/claude/ai-advisor-page-improvement-a581tg
e20e9b0 docs(tasks): Mark W-V25 APPROVED after PM verification — advisor recommendation/return-metrics/PDF fixes confirmed clean, plus PM hotfix for send_file import
55bbd94 fix(advisor): import send_file to unblock PDF report download endpoint
6a94651 fix(advisor): resolve recommendation quantity pricing, return metrics import, and PDF report (W-V25)
73a7b19 Merge pull request #31 from Bozzbuzz/claude/ai-advisor-page-improvement-a581tg
```

### B. Raw `git status`
```
On branch main
Your branch is up to date with 'origin/main'.

Changes not staged for commit:
  (use "git add <file>..." to update what will be committed)
  (use "git restore <file>..." to discard changes in working directory)
	modified:   modules/market_intelligence.py
	modified:   templates/market_intelligence.html

Untracked files:
  (use "git add <file>..." to include in what will be committed)
	.claude/
	data/scan_history/user_5.json
	data/watchlists/user_5.json
	docs/tasks/responses/2026-08-29-wv26-market-intelligence-fake-static-data-response.md
	tests/test_wv26_market_intelligence_fixes.py

no changes added to commit (use "git add" and/or "git commit -a")
```

### C. Raw `git diff --stat origin/main`
```
 modules/market_intelligence.py     | 296 +++++++++++++++++++++++++++++++++----
 templates/market_intelligence.html |  45 ++++--
 2 files changed, 296 insertions(+), 45 deletions(-)
```

### D. Raw Track A Diff (`modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py`)
```
git diff origin/main -- modules/scoring.py modules/risk.py modules/recommendation.py modules/market_regime.py
# (Output kosong / 0 baris berubah)
```
