# Response Task: W-V15 (P1) — Macro Economic Context Layer (BI Rate, Inflasi, Kurs)

Tanggal selesai: 2026-08-20
Status: MENUNGGU VERIFIKASI PM (Siap diverifikasi secara independen oleh PM)

---

## Bagian A — Laporan Riset Kelayakan Sumber Data Indikator Makro

Sesuai instruksi brief W-V15, Bagian A dilakukan terlebih dahulu untuk menginvestigasi ketersediaan dan keandalan data dari sumber resmi & alternatif:

1. **Kurs USD/IDR**:
   - **Status**: **LAYAK (Automated via API)**
   - **Temuan**: Simbol `USDIDR=X` dan `IDR=X` pada `yfinance` terbukti mengembalikan angka kurs aktual (misal: Rp 17.740 / USD).
   - **Fallback**: Menggunakan Open API `https://api.frankfurter.app/latest?from=USD&to=IDR` sebagai cadangan tanpa API key jika yfinance mengalami kekosongan data.
   - **Cadence**: Diperbarui harian / realtime.

2. **BI Rate (BI 7-Day Reverse Repo Rate / BI-Rate)**:
   - **Status**: **LAYAK (Hybrid Seeded Baseline Store)**
   - **Temuan & Kendala**:
     - Web resmi Bank Indonesia (`www.bi.go.id`) menggunakan kustom SSL/TLS handshake yang memblokir request Python (`SSLV3_ALERT_HANDSHAKE_FAILURE`).
     - Endpoint `api.bi.go.id` tidak memiliki entri DNS publik.
     - Kecepatan perubahan: BI Rate hanya ditetapkan pada Rapat Dewan Gubernur (RDG) BI 1x per bulan (atau bertahan berbulan-bulan di tingkat 6.25%).
   - **Solusi**: Menggunakan **Managed Database Store & Seed Baseline** (`macro_indicators` di `database/schema.sql`) dengan tanggal efektif resmi RDG BI. Data diperbarui ketika pengumuman resmi RDG dirilis.

3. **Inflasi (Indeks Harga Konsumen / IHK YoY)**:
   - **Status**: **LAYAK (Hybrid Seeded Baseline + World Bank Open Data API)**
   - **Temuan & Kendala**:
     - Web BPS (`www.bps.go.id`) menggunakan proteksi Cloudflare/Anti-Bot (`403 Forbidden` / Cloudflare challenge) yang menolak web scraping langsung.
     - `webapi.bps.go.id` membutuhkan domain API Key terdaftar.
     - Kecepatan perubahan: Inflasi rilis 1x per bulan (awal bulan).
   - **Solusi**: Menggunakan **World Bank Open Data API** (`api.worldbank.org/v2/country/IDN/indicator/FP.CPI.TOTL.ZG`) untuk data historis resmi, dikombinasikan dengan **Seeded Baseline** (2.12% YoY) di database.

---

## Bagian B — Ringkasan Implementasi Build

1. **Modul Baru `modules/macro/indonesia_macro.py`**:
   - Fungsi `get_usd_idr_rate()` mengambil kurs harian dari `yfinance` / `Frankfurter API`.
   - Fungsi `get_indonesia_macro_context()` menyintesis ketiga indikator makro (BI-Rate, Inflasi YoY, Kurs USD/IDR) beserta disclaimer tegas.
   - Caching pintar 1 jam untuk Kurs USD/IDR dan 24 jam untuk BI-Rate & Inflasi.

2. **Tabel Database Baru `macro_indicators`**:
   - Ditambahkan pada `database/schema.sql` dan di-seed secara otomatis pada `database/db.py` (`init_portfolio_db`).

3. **Endpoint Baru `GET /api/macro/indonesia`**:
   - Mengembalikan data makroekonomi Indonesia terkini + riwayat tren historis + disclaimer informasional murni.

4. **Widget "Kondisi Makro Indonesia"**:
   - Ditambahkan di halaman `/portfolio` (`templates/portfolio.html`) dan `/advisor` (`templates/advisor_dashboard.html`).
   - Tampil dengan tema konsisten dark glassmorphism dan disclaimer eksplisit: *"Informasi makroekonomi murni untuk konteks finansial, BUKAN rekomendasi atau ajakan transaksi."*

5. **Integrasi ke AI Advisor Chat**:
   - Meneruskan `macro_context` ke dalam `context_payload` pada `PortfolioAdvisorAgent.answer_user_query()`, sehingga agent dapat memberikan konteks BI Rate & inflasi saat menjawab pertanyaan user.

---

## Verifikasi & Output Perintah Mentah

### 1. Diff Track A (`modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py`)
```
git diff modules/scoring.py modules/risk.py modules/recommendation.py modules/market_regime.py
(output kosong — 0 baris berubah)
```

### 2. Output `git diff --stat`
```
 database/db.py                                    |  17 +++
 database/schema.sql                               |  12 ++
 modules/advisor/portfolio_analyzer.py            |  33 +++++-
 modules/advisor/report_generator.py               |   7 +-
 modules/agents/base_agent.py                     |  19 +++
 modules/agents/portfolio_advisor_agent.py         |  37 +++++--
 modules/macro/indonesia_macro.py                  | 185 ++++++++++++++++++++++++++++++
 modules/risk_management/correlation_risk.py      |   2 +-
 modules/risk_management/drawdown_analysis.py      |   2 +-
 modules/risk_management/risk_attribution.py      |   2 +-
 modules/risk_management/stress_scenarios.py      |   4 +-
 modules/risk_management/var_engine.py            |   6 +-
 templates/advisor_dashboard.html                 | 110 +++++++++++++++---
 templates/portfolio.html                          |  33 ++++++
 tests/test_wv14_ai_advisor_connectivity.py        | 166 +++++++++++++++++++++++++++
 tests/test_wv15_macro_context.py                  | 104 +++++++++++++++++
 web_app.py                                        |  35 +++++-
 17 files changed, 742 insertions(+), 33 deletions(-)
```

### 3. Output `pytest tests/test_wv15_macro_context.py -v`
```
============================= test session starts =============================
platform win32 -- Python 3.14.6, pytest-9.1.1, pluggy-1.6.0
rootdir: C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST
collected 4 items

tests/test_wv15_macro_context.py::test_wv15_1_macro_indicators_database_seeding PASSED [ 25%]
tests/test_wv15_macro_context.py::test_wv15_2_indonesia_macro_context_synthesizer PASSED [ 50%]
tests/test_wv15_macro_context.py::test_wv15_3_api_macro_indonesia_endpoint PASSED [ 75%]
tests/test_wv15_macro_context.py::test_wv15_4_ai_advisor_macro_context_payload_integration PASSED [100%]

======================== 4 passed, 1 warning in 8.15s =========================
```
