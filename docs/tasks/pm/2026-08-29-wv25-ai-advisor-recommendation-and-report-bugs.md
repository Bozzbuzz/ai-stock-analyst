# Task: W-V25 (KRITIS) — AI Advisor: Rekomendasi BUY/SELL Salah Total, Return Metrics Selalu 0%, & PDF Report Kosong

Tanggal dibuka: 2026-08-29
Prioritas: KRITIS (Bug #1 merusak fungsi INTI AI Advisor untuk hampir semua user nyata)
Dibuka oleh: PM (ditemukan lewat audit fungsional mendalam Task #13 — AI Advisor chat & recommendation quality)

## Konteks: Kenapa Task Ini Ada

Melanjutkan audit mendalam AI Advisor setelah W-V24 (endpoint legacy tanpa auth). PM membaca
`modules/advisor/portfolio_analyzer.py`, `modules/advisor/recommendation_engine.py`, dan
`modules/advisor/report_generator.py` secara langsung, lalu memverifikasi setiap temuan lewat
reproduksi nyata (server Flask + Flask test client), bukan cuma membaca kode.

**Catatan penting soal metode verifikasi Bug #1**: di sandbox PM, yfinance diblokir total sehingga
`enrich_equity_holding()` selalu jatuh ke fallback statis (`intrinsic_value: None`) — kondisi ini
MENYEMBUNYIKAN Bug #1 dari pengujian end-to-end biasa karena kalkulasi yang bermasalah di-skip kalau
`fair_value` adalah `None`. PM membuktikan bug ini dengan me-monkeypatch `enrich_equity_holding`
untuk mensimulasikan kondisi PRODUCTION sungguhan (di mana yfinance berhasil dan `intrinsic_value`
terisi angka nyata) — reproduksi lengkap ada di bawah. **Team IDEA WAJIB reproduksi ulang dengan
metode yang sama (mock intelligence data dengan intrinsic_value terisi), JANGAN cuma tes dengan data
kosong/None yang secara tidak sengaja menyembunyikan bug ini.**

## Bug #1 (KRITIS): `cur_price` Dihitung dari TOTAL Nilai Posisi, Bukan Harga Per-Saham — Merusak SEMUA Rekomendasi BUY/SELL/HOLD

**Akar masalah**: `analyze_user_portfolio()` di `modules/advisor/portfolio_analyzer.py`, saat
membangun list `holding_weights` (~baris 127-140, yang kemudian dikembalikan sebagai `top_holdings`
di response API), TIDAK MENYERTAKAN key `"quantity"` ke dalam dict yang di-append:
```python
holding_weights.append({
    "symbol": h.get("symbol"),
    "name": h.get("name") or h.get("symbol"),
    "asset_class": h.get("asset_class"),
    "physical_subcategory": h.get("physical_subcategory"),
    "last_valued_at": h.get("last_valued_at"),
    "sector": h.get("sector"),
    "current_value": val,
    "weight_pct": weight_pct,
    "unrealized_pnl": float(h.get("unrealized_pnl", 0.0)),
    "fair_value": h.get("fair_value"),
    "technical_score": h.get("technical_score"),
    "market_regime": h.get("market_regime")
    # <-- TIDAK ADA "quantity" DI SINI, padahal `h` (dari get_account_holdings()) PUNYA field ini!
})
```

Padahal `h` (holding mentah dari `get_account_holdings()` di `modules/portfolio_core/holdings_engine.py`)
SUDAH punya field `quantity` yang benar — field ini cuma tidak ikut disalin ke `holding_weights`.

Akibatnya, DUA tempat yang menghitung "harga saat ini per saham" dari `top_holdings`/`holding_weights`
SELALU salah (karena `.get("quantity", 1.0)` selalu jatuh ke default `1.0`, sebab key-nya memang
tidak ada):

1. `portfolio_analyzer.py` sendiri, saat menghitung `weighted_fair_value_upside_pct` (~baris 158):
   ```python
   cur_price = hw.get("current_value") / (float(hw.get("quantity", 1.0)) or 1.0)
   ```
2. `recommendation_engine.py`, saat menghitung `upside_pct` untuk setiap holding (~baris 76-77):
   ```python
   qty = float(h.get("quantity", 1.0)) or 1.0
   cur_price = val / qty if qty > 0 else 0.0
   ```

Untuk SEMUA holding dengan `quantity != 1` (yaitu, hampir semua posisi saham nyata — investor jarang
cuma punya 1 lembar saham), `cur_price` yang dihasilkan adalah TOTAL NILAI POSISI (`current_value`),
BUKAN harga per-lembar. Karena `fair_value`/`intrinsic_value` selalu dalam satuan **per-saham** (mis.
Rp 6.000/lembar), sementara `current_value` total posisi biasanya JUTAAN rupiah, hasil `upside_pct`
akan selalu berupa angka negatif ekstrem mendekati -100%, membuat SETIAP saham (termasuk yang
benar-benar undervalued) tampak "overvalued -99%" dan otomatis diklasifikasikan **SELL**.

**Reproduksi PM** (server Flask + Flask test client, `enrich_equity_holding` di-mock supaya
`intrinsic_value` terisi angka nyata Rp 6.000/lembar — mensimulasikan kondisi production dengan
yfinance berhasil):
- Portofolio: 1000 lembar saham `QTYBUG` @ Rp 5.000/lembar (nilai posisi Rp 5.000.000) + Rp
  20.000.000 cash di akun terpisah (supaya `weight_pct` saham tetap ~20%, di bawah ambang batas
  konsentrasi 25% yang bisa membingungkan hasil tes).
- Fair value (intrinsic_value) di-mock = Rp 6.000/lembar → **upside SEBENARNYA = +20%**,
  technical_score=80, market_regime=BULLISH → SEHARUSNYA diklasifikasikan **BUY** (kriteria BUY di
  `recommendation_engine.py`: upside≥15%, tech_score≥55, regime BULLISH/RECOVERY — semua kriteria
  terpenuhi).
- Hasil NYATA dari `POST /api/advisor/analyze`: `weighted_fair_value_upside_pct = -99.88` (bukan
  +20.0).
- Hasil NYATA dari `POST /api/advisor/recommendations`: `QTYBUG` masuk **`sell_recommendations`**
  dengan `fair_value_upside_pct: -99.88` dan rationale **"Price is significantly overvalued (-99.88%
  discount) or technical breakdown under BULLISH regime."** — padahal saham ini SEHARUSNYA
  direkomendasikan BUY.
- Perhitungan manual PM konsisten dengan bug: `(6000 - 5000000) / 5000000 * 100 = -99.88%` (memakai
  `current_value` Rp 5.000.000 sebagai "harga", bukan `current_value/quantity` = Rp 5.000 yang benar).

**Dampak**: ini merusak TOTAL kegunaan fitur rekomendasi AI Advisor untuk hampir SEMUA user nyata
(siapa pun yang memegang lebih dari 1 lembar saham, yaitu praktis semua investor retail Indonesia
yang beli dalam satuan lot/100 lembar+). Metrik "Weighted Fair Value Upside" yang ditampilkan di
dashboard AI Advisor juga akan SELALU menunjukkan angka negatif ekstrem yang menyesatkan.

### Fix yang Diharapkan

Tambahkan `"quantity": h.get("quantity", 1.0)` ke dict yang di-append di `holding_weights.append(...)`
(`portfolio_analyzer.py`, ~baris 127-140), supaya field ini ikut terbawa ke `top_holdings` dan bisa
dipakai dengan benar oleh `recommendation_engine.py` maupun perhitungan `weighted_fv_upside_sum` di
file yang sama. **Verifikasi ulang bahwa SETELAH fix, reproduksi kasus PM di atas (1000 lembar @ Rp
5.000, fair value Rp 6.000) menghasilkan `upside_pct` mendekati **+20.0%** dan diklasifikasikan
**BUY**, bukan lagi -99.88%/SELL.**

## Bug #2 (TINGGI): Return Metrics (TWR/XIRR) di AI Advisor SELALU 0% — Import Nama Fungsi Salah

**Akar masalah**: `analyze_user_portfolio()` di `portfolio_analyzer.py` (~baris 216) memanggil:
```python
from modules.performance.return_metrics import calculate_portfolio_returns
ret_data = calculate_portfolio_returns(user_id, account_id=account_id, db_path=db_path)
if ret_data.get("status") == "SUCCESS":
    returns_summary["twr_pct"] = ret_data.get("twr_pct", 0.0)
    returns_summary["xirr_pct"] = ret_data.get("xirr_pct", 0.0)
```
TAPI fungsi bernama `calculate_portfolio_returns` **TIDAK PERNAH ADA** di
`modules/performance/return_metrics.py` — fungsi yang benar-benar ada di file itu bernama
**`calculate_user_return_metrics(user_id, db_path=None)`** (perhatikan urutan kata & tidak ada
parameter `account_id`). Import yang salah ini men-trigger `ImportError` SETIAP KALI
`analyze_user_portfolio()` dipanggil, yang langsung tertangkap oleh blok `except Exception` generik
di sekelilingnya dan diam-diam mengembalikan default `{"twr_pct": 0.0, "xirr_pct": 0.0}` — TIDAK
PERNAH ada TWR/XIRR sungguhan yang tampil di AI Advisor.

**Bug lapis kedua (bahkan kalau nama fungsi diperbaiki)**: `calculate_user_return_metrics()` yang
benar-benar ada TIDAK PERNAH mengembalikan key `"status"` sama sekali (dikonfirmasi PM lewat
`grep '"status"' modules/performance/return_metrics.py` — nihil hasil). Jadi baris
`if ret_data.get("status") == "SUCCESS":` akan **SELALU False** walaupun nama fungsinya sudah benar,
karena `ret_data.get("status")` akan selalu `None`. Field yang tersedia untuk mengecek validitas hasil
adalah `has_valid_metrics` (lihat definisi fungsi tersebut).

**Reproduksi PM**: log server menunjukkan warning berikut TERJADI SETIAP KALI
`analyze_user_portfolio()`/`generate_portfolio_recommendations()`/`generate_portfolio_report_json()`
dipanggil (dikonfirmasi 11x dalam satu sesi tes singkat):
```
[WARNING] modules.advisor.portfolio_analyzer: Error fetching return metrics in analyzer:
cannot import name 'calculate_portfolio_returns' from 'modules.performance.return_metrics'
```

### Fix yang Diharapkan

Ganti import jadi `from modules.performance.return_metrics import calculate_user_return_metrics`,
panggil dengan signature yang benar (`calculate_user_return_metrics(user_id, db_path=db_path)` —
TANPA parameter `account_id`, karena fungsi ini scoped ke seluruh akun user, bukan per-akun; kalau
`account_id` filtering memang dibutuhkan di level AI Advisor, itu di luar scope fungsi return_metrics
yang ada — didiskusikan dulu kalau ternyata memang perlu, jangan ubah signature `calculate_user_return_metrics`
tanpa approval PM karena dipakai juga oleh fitur Portfolio W-V13 yang sudah diverifikasi benar). Ganti
kondisi pengecekan dari `if ret_data.get("status") == "SUCCESS":` menjadi cek yang sesuai dengan
struktur field yang benar-benar dikembalikan fungsi ini (mis. `if ret_data.get("has_valid_metrics"):`
atau field lain yang sesuai — cek definisi fungsinya langsung di
`modules/performance/return_metrics.py`).

## Bug #3 (SEDANG-TINGGI): PDF Report AI Advisor Kosong Total (Cuma 1 Halaman Blank)

**Akar masalah**: `export_portfolio_report_pdf()` di `modules/advisor/report_generator.py`
(~baris 71-97) memanggil `generate_portfolio_report_json()` untuk membangun data laporan lengkap
(`report_json`), TAPI variabel `report_json` itu **TIDAK PERNAH DIPAKAI** untuk menulis konten PDF
apa pun:
```python
report_json = generate_portfolio_report_json(user_id, account_id=account_id, db_path=db_path)
# report_json tidak pernah dipakai lagi setelah baris ini!
...
writer = PdfWriter()
writer.add_blank_page(width=612, height=792)  # <-- HALAMAN KOSONG, tidak ada konten sama sekali
with open(output_path, "wb") as f:
    writer.write(f)
```
Docstring fungsi ini mengklaim "Generates and saves a PDF report containing the executive summary,
asset allocations, and AI recommendations" — TAPI implementasinya cuma membuat 1 halaman PDF kosong
tanpa teks/data apa pun. User yang men-download laporan PDF dari `/api/advisor/report?format=pdf`
akan menerima file PDF yang valid secara format TAPI 100% kosong.

**Kenapa lolos tidak terdeteksi**: test yang ada (`test_w11_5_4_report_generator_json_and_pdf`,
`tests/test_wv11_5_ai_advisor.py` baris ~183-187) HANYA mengecek `os.path.exists(generated_path)` dan
`os.path.getsize(generated_path) > 0` — halaman PDF kosong tetap punya ukuran file > 0 byte (ada
struktur PDF minimal), jadi assertion ini LOLOS meski kontennya benar-benar kosong. Test tidak pernah
membuka/membaca isi teks PDF untuk memverifikasi konten sungguhan ada di dalamnya.

### Fix yang Diharapkan

Implementasikan penulisan konten sungguhan ke PDF menggunakan data dari `report_json` yang sudah
dibangun (executive summary, asset allocation, top holdings, AI recommendations BUY/HOLD/SELL,
risk alerts) — boleh pakai library PDF apa pun yang sudah ada di project (`pypdf` untuk manipulasi
dasar biasanya tidak cukup untuk menulis teks terformat; cek apakah `reportlab` atau library serupa
sudah ada di `requirements.txt`, atau tambahkan salah satu yang ringan kalau belum ada — didiskusikan
dulu kalau butuh dependency baru). Update juga test yang ada supaya benar-benar memverifikasi ADA
konten teks di dalam PDF (mis. ekstrak teks dari PDF hasil generate dan assert beberapa string kunci
seperti nilai portofolio atau simbol saham benar-benar muncul di dalamnya), bukan cuma cek ukuran
file.

## Batasan Keras (Non-Negotiable)

- **`modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py`
  adalah Track A** — TIDAK BOLEH berubah sama sekali. Task ini HANYA menyentuh
  `modules/advisor/portfolio_analyzer.py`, `modules/advisor/recommendation_engine.py`, dan
  `modules/advisor/report_generator.py` (plus test terkait).
- **Jangan ubah signature/logika `calculate_user_return_metrics()`** di
  `modules/performance/return_metrics.py` — fungsi ini sudah diverifikasi benar oleh PM untuk fitur
  Portfolio W-V13 (XIRR/TWR). Task ini hanya memperbaiki cara `portfolio_analyzer.py` MEMANGGILNYA.
- **Jangan ubah logika `enrich_equity_holding()`** di `modules/portfolio_core/equity_enricher.py` —
  fungsi ini sudah benar (menyertakan `quantity` di source data), bug-nya murni di
  `portfolio_analyzer.py` yang gagal menyalin field itu ke `holding_weights`.
- **Tidak mengubah data live** saat testing — pakai database terisolasi/fixtures.
- **PENTING untuk Bug #1**: saat menulis test baru, WAJIB mock/inject `intelligence.intrinsic_value`
  dengan angka NYATA (bukan `None`) supaya test benar-benar melewati jalur kode yang buggy — pola
  yang sama seperti reproduksi PM di atas (monkeypatch `enrich_equity_holding` atau modul yang
  dipakainya, JANGAN bergantung pada yfinance sungguhan yang gagal total di sandbox manapun).

## Definition of Done / Checklist

- [ ] Bug #1: `holding_weights` di `portfolio_analyzer.py` menyertakan field `quantity` yang benar;
      test baru dengan `intrinsic_value` di-mock ke angka nyata membuktikan saham dengan upside asli
      +20% (harga Rp 5.000/lembar, fair value Rp 6.000/lembar) diklasifikasikan **BUY** (bukan SELL)
      dan `weighted_fair_value_upside_pct` mendekati **+20%** (bukan -99.88%)
- [ ] Bug #2: import `calculate_user_return_metrics` (nama benar) dengan signature yang benar, kondisi
      pengecekan status disesuaikan dengan field yang benar-benar dikembalikan fungsi tersebut; test
      baru membuktikan `analyze_user_portfolio()` TIDAK memicu warning "cannot import name" di log,
      dan `return_metrics.twr_pct`/`xirr_pct` menampilkan angka non-zero yang masuk akal untuk
      portofolio dengan histori transaksi yang jelas
- [ ] Bug #3: `export_portfolio_report_pdf()` menghasilkan PDF dengan konten sungguhan (bukan halaman
      kosong); test yang ada di-update untuk memverifikasi konten teks benar-benar ada, bukan cuma
      ukuran file > 0
- [ ] Sistem AI Advisor lain (chat `/api/advisor/chat`, quota endpoint, agent framework) TIDAK
      TERPENGARUH — tetap berfungsi normal sesudah perubahan
- [ ] `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py`
      — tidak berubah
- [ ] `git status` bersih di branch kerja
- [ ] `pytest tests/ -v` — FULL SUITE, semua pass (kecuali kegagalan jaringan sandbox yang sudah
      terdokumentasi, itu boleh diabaikan kalau memang sama persis)
- [ ] Response ditulis di
      `docs/tasks/responses/2026-08-29-wv25-ai-advisor-recommendation-and-report-bugs-response.md`,
      menyertakan raw output `git log --oneline`, `git status`, `git diff --stat`, Track A diff kosong,
      `pytest -v` (full suite), dan bukti reproduksi SEBELUM fix + bukti sudah benar SESUDAH fix untuk
      KETIGA bug (terutama Bug #1 — WAJIB pakai mock intrinsic_value nyata, bukan None)
- [ ] Response **TIDAK BOLEH** menulis "APPROVED" — status harus `MENUNGGU VERIFIKASI PM`, siap
      diverifikasi secara independen oleh PM
