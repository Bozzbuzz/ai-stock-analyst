# Task: W-V26 (TINGGI) — Market Intelligence: "Live" Data yang Sebenarnya Statis/Palsu Total (Macro Dashboard & AI Alerts)

Tanggal dibuka: 2026-08-29
Prioritas: TINGGI (data integrity — user bisa mengambil keputusan trading berdasarkan angka fiktif
yang disajikan seolah live)
Dibuka oleh: PM (ditemukan lewat audit fungsional mendalam Task #14 — Market Intelligence Technical
Scanner & macro accuracy)

## Konteks: Kenapa Task Ini Ada

PM membaca penuh `modules/market_intelligence.py` (613 baris, fungsi `generate_market_intelligence()`)
dan `templates/market_intelligence.html`. Bagian breadth/RS ranking/breakout scanner/sector rotation
dikonfirmasi BENAR — dihitung dari data yfinance sungguhan (EMA, RSI, 52-week high/low, semuanya
formula standar dan benar). **TAPI 2 bagian dari halaman ini ternyata data statis/hardcoded yang
TIDAK PERNAH di-fetch dari sumber mana pun**, disajikan ke user seolah-olah live/real-time.

## Bug #1 (TINGGI): "Macro & Global Commodities Dashboard" 100% Angka Statis Hardcoded, Tidak Pernah Berubah

`modules/market_intelligence.py` ~baris 471-486:
```python
macro_assets = [
    {"symbol": "USD/IDR", "name": "Rupiah FX", "value": "15,845", "change": "+0.15%", ...},
    {"symbol": "GOLD", "name": "Gold Commodity", "value": "$2,385.40", "change": "+0.85%", ...},
    {"symbol": "OIL (WTI)", "name": "Crude Oil", "value": "$81.40", "change": "-0.45%", ...},
    {"symbol": "COAL (NEWC)", "name": "Newcastle Coal", "value": "$134.50", "change": "+1.20%", ...},
    {"symbol": "NICKEL", "name": "LME Nickel", "value": "$17,250", "change": "+2.10%", ...},
    {"symbol": "CPO", "name": "Malaysian Palm Oil", "value": "MYR 3,920", "change": "+0.55%", ...},
    {"symbol": "BTC/USD", "name": "Bitcoin", "value": "$67,420", "change": "+3.40%", ...},
    {"symbol": "S&P 500", ...}, {"symbol": "NASDAQ", ...}, {"symbol": "DOW JONES", ...},
    {"symbol": "HANG SENG", ...}, {"symbol": "NIKKEI 225", ...}, {"symbol": "SHANGHAI", ...}
]
```
Ini adalah literal Python list yang di-hardcode di kode sumber — **BUKAN hasil fetch dari API/provider
apa pun**. PM konfirmasi lewat `grep` di seluruh codebase: tidak ada baris kode lain yang pernah
menulis/meng-update dict ini, tidak ada `yf.download`/`requests.get` untuk emas/minyak/batubara/nikel/
CPO/BTC/indeks global di file ini maupun di file manapun. Nilai-nilai ini FROZEN sejak kode ini
ditulis — kalau harga emas dunia sudah naik/turun ratusan dolar sejak saat itu, angka `$2,385.40` yang
ditampilkan ke user TETAP SAMA selamanya, tidak peduli kapan halaman dibuka.

**Frontend menampilkan ini sebagai data live**: `templates/market_intelligence.html` merender
`data.macro_assets` (~baris 178-181, container `mi-macro-container`) di bawah judul section
**"Macro & Global Commodities Dashboard"** (ikon globe), dan subtitle halaman di bagian atas
(~baris 15) secara eksplisit mengklaim: **"Real-time macro analysis, sector rotation, relative
strength, and institutional strength metrics."** — klaim "real-time" ini TIDAK BENAR untuk section
macro assets, karena section itu murni angka beku yang di-hardcode di kode sumber.

## Bug #2 (TINGGI): Panel "Live AI Alerts" Selalu Menyisipkan 4 Alert Palsu yang Sama, dengan Timestamp Fiktif

`modules/market_intelligence.py` ~baris 508-524:
```python
fallback_alerts = [
    {"type": "BREAKOUT", "ticker": "BBCA", "msg": "Volume spike 1.8x, menembus resisten kunci 9,850.", ...},
    {"type": "FOREIGN FLOW", "ticker": "BMRI", "msg": "Akumulasi asing bersih > Rp 120B dalam 2 jam terakhir.", ...},
    {"type": "GOLDEN CROSS", "ticker": "AMMN", "msg": "EMA20 memotong EMA50 ke atas pada grafik daily.", ...},
    {"type": "RSI OVERSOLD", "ticker": "UNVR", "msg": "RSI(14) menyentuh level 28.4 (Potensi technical rebound).", ...}
]

all_raw_alerts = dynamic_alerts + fallback_alerts   # <-- SELALU digabung, apa pun kondisi dynamic_alerts
...
for item in sorted(all_raw_alerts, key=lambda x: x.get("priority", 50), reverse=True):
    ...
    if len(unique_alerts) >= 6:
        break
```
Keempat `fallback_alerts` ini SELALU dicampur ke `all_raw_alerts` TANPA SYARAT (bukan cuma dipakai
kalau `dynamic_alerts` kosong/kurang) — dan karena diberi priority tinggi (95, 90, 85, 80), mereka
hampir pasti lolos ke 6 alert teratas yang ditampilkan, menggeser alert asli yang benar-benar dihitung
dari data pasar hari itu. Lebih parah lagi, setiap alert (termasuk yang palsu) diberi timestamp
buatan yang dihitung mundur dari waktu sekarang (`now_dt - timedelta(minutes=idx*18+7)`, ~baris
529-531) — jadi alert palsu "Volume spike 1.8x BBCA" akan selalu tampil dengan label waktu seperti
**"07:23 WIB"** atau **"beberapa menit lalu"**, seolah-olah baru saja terjadi HARI INI, padahal itu
teks statis yang sama persis akan muncul lagi besok, minggu depan, dan seterusnya.

**Frontend melabeli ini sebagai "Live"**: `templates/market_intelligence.html` ~baris 203-210
menampilkan section ini dengan judul **"Live AI Alerts"** disertai ikon petir yang animasinya
`animate-pulse` (efek berdenyut, kesan real-time) dan tombol "Refresh Live Alerts".

### Dampak Nyata

Aplikasi ini ("AI Stock Analyst") menjual dirinya sebagai alat analisis pasar saham berbasis data.
User yang melihat "Live AI Alerts" atau "Macro & Global Commodities Dashboard" secara wajar
mengasumsikan angka-angka itu mencerminkan kondisi pasar SAAT INI, lalu bisa mengambil keputusan
trading (mis. FOMO ikut beli BBCA karena "baru saja" ada volume spike, padahal itu teks statis dari
kode yang ditulis entah kapan). Ini murni masalah integritas data, terlepas dari apakah user benar
melakukan trading berdasarkan itu atau tidak — mengklaim "real-time"/"live" untuk data yang beku
adalah representasi yang salah.

## Batasan Keras (Non-Negotiable)

- **`modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py`
  adalah Track A** — TIDAK BOLEH berubah sama sekali. Task ini HANYA menyentuh
  `modules/market_intelligence.py` dan `templates/market_intelligence.html`.
- **Jangan ubah logika breadth/RS ranking/breakout scanner/sector rotation** — semua bagian itu sudah
  diverifikasi PM benar (dihitung dari data yfinance sungguhan, formula EMA/RSI/52-week high-low
  standar dan tepat). Task ini HANYA soal 2 section yang murni statis di atas.
- **Tidak mengubah data live** saat testing — pakai database terisolasi/fixtures/mock data provider
  seperti biasa (untuk simulasi tanpa bergantung pada yfinance yang diblokir sandbox).

## Fix yang Diharapkan (diskusikan dulu dengan PM/User kalau perlu keputusan produk)

**Untuk Bug #1 (Macro Assets)**, pilih salah satu (didiskusikan dulu kalau ragu, karena ini pilihan
produk, bukan cuma teknis):
- **Opsi A (direkomendasikan)**: Ambil data ini dari sumber sungguhan (mis. via `yfinance` untuk
  simbol yang tersedia seperti emas `GC=F`, minyak `CL=F`, indeks global `^GSPC`/`^IXIC`/`^DJI`/
  `^HSI`/`^N225`/`000001.SS`, forex `USDIDR=X`, BTC `BTC-USD` — semuanya simbol standar yfinance),
  dengan fallback yang JELAS DILABELI kalau fetch gagal (misal field `"is_live": false` atau teks
  "Data tidak tersedia" alih-alih angka statis yang menyamar sebagai data asli).
- **Opsi B**: Kalau fetch data komoditas/global sungguhan di luar scope saat ini, tambahkan
  disclaimer yang jelas di UI (mis. label "Estimasi/Ilustratif" di header section, dan field
  `"is_static_placeholder": true` di response API) supaya user TIDAK disesatkan mengira ini data
  real-time. Ubah juga subtitle halaman (~baris 15 `market_intelligence.html`) supaya tidak lagi
  mengklaim "Real-time macro analysis" untuk section yang statis.

**Untuk Bug #2 (Fake AI Alerts)**:
- Hapus `fallback_alerts` dari penggabungan TANPA SYARAT. Kalau memang dibutuhkan sebagai fallback
  untuk kondisi ketika `dynamic_alerts` kosong (mis. market tutup/tidak ada data), gunakan HANYA
  ketika `len(dynamic_alerts) == 0`, dan beri label yang jujur (mis. `"type": "INFO"`,
  atau flag `"is_sample": true`) — JANGAN dicampur permanen dengan flag "Live" dan timestamp fiktif
  yang berpura-pura baru terjadi.
- Kalau `dynamic_alerts` kosong dan tidak ada fallback yang jujur, lebih baik tampilkan state kosong
  yang jelas ("Tidak ada alert signifikan saat ini") daripada memaksa menampilkan data palsu supaya
  panel terlihat "aktif".

## Definition of Done / Checklist

- [ ] Section "Macro & Global Commodities Dashboard" tidak lagi menampilkan angka statis yang
      menyamar sebagai data live TANPA disclaimer — baik lewat fetch data sungguhan (Opsi A) ATAU
      lewat pelabelan jujur sebagai data ilustratif (Opsi B), sertakan alasan pilihan di response
- [ ] Panel "Live AI Alerts" tidak lagi mencampur `fallback_alerts` statis secara permanen/tanpa
      syarat dengan alert yang benar-benar dihitung dari data pasar hari itu
- [ ] Kalau memakai fetch data sungguhan (Opsi A untuk Bug #1): test baru dengan mock provider yang
      membuktikan nilai yang ditampilkan berubah sesuai data mock, bukan statis
- [ ] `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py`
      — tidak berubah
- [ ] Breadth/RS ranking/breakout scanner/sector rotation TIDAK TERPENGARUH — tetap berfungsi normal
- [ ] `git status` bersih di branch kerja
- [ ] `pytest tests/ -v` — FULL SUITE, semua pass (kecuali kegagalan jaringan sandbox yang sudah
      terdokumentasi, itu boleh diabaikan kalau memang sama persis)
- [ ] Response ditulis di
      `docs/tasks/responses/2026-08-29-wv26-market-intelligence-fake-static-data-response.md`,
      menyertakan raw output `git log --oneline`, `git status`, `git diff --stat`, Track A diff kosong,
      `pytest -v` (full suite), dan penjelasan pilihan fix (Opsi A/B) beserta buktinya
- [ ] Response **TIDAK BOLEH** menulis "APPROVED" — status harus `MENUNGGU VERIFIKASI PM`, siap
      diverifikasi secara independen oleh PM
