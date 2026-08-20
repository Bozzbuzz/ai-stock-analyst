# Task: W-V15 (P1) — Macro Economic Context Layer (BI Rate, Inflasi, Kurs)

Tanggal dibuka: 2026-08-20
Prioritas: TINGGI (Fase 1 dari epic "Macro-Aware Net Worth Intelligence")
Dibuka oleh: PM (via diskusi visi produk dengan User)

## Latar Belakang & Visi Produk

User menyampaikan arah besar produk ini: aplikasi akan menampilkan **seluruh aset seseorang di Indonesia**
(bergerak dan tidak bergerak — saldo bank, valas, crypto, RDN di berbagai bank/broker, dst) secara aktual, dan
menempatkan portofolio itu dalam **konteks kondisi ekonomi global & nasional** (BI rate, inflasi, dll).
Eksplisit dari User: **aplikasi ini tidak berjualan produk investasi** — perannya murni menginformasikan kondisi
aset aktual terhadap konteks makro, bukan memberi ajakan transaksi.

PM audit kesiapan arsitektur untuk visi ini:
- **Sudah siap**: multi-akun lintas institusi (`accounts` W-V10/W-V11 dengan tipe `EQUITY_BROKER`,
  `BANK_DEPOSIT`, `CRYPTO_EXCHANGE`) sudah mendukung "beberapa RDN di beda bank" tanpa perlu perubahan struktur.
- **Gap total**: TIDAK ADA satupun data makro (BI rate, inflasi, kurs) di codebase manapun — ini murni
  kapasitas baru dari nol.

Task ini adalah **Fase 1** dari epic besar (Fase 2: kategori aset tidak bergerak; Fase 3: liabilities/beban
kepemilikan + future value projection — kedua fase itu BELUM dibrief, menyusul setelah Fase 1 selesai dan
arahnya lebih jelas).

## Kenapa Riset Dulu, Bukan Langsung Build

Berbeda dari data saham (yfinance, sudah reliable & dipakai project ini), **BI (Bank Indonesia) dan BPS (Badan
Pusat Statistik) tidak punya API publik yang mudah dipakai** seperti yfinance. Ini persis situasi yang dihadapi
W-V13.2 (dividend data yfinance IDX) — task itu dimulai dengan riset kelayakan sebelum membangun apa pun, dan
terbukti berharga (ditemukan data LAYAK dengan 17-48 titik historis per emiten). Task ini WAJIB mengikuti pola
yang sama: **riset kelayakan dulu, baru build, dan build HANYA jika riset menyatakan layak.**

## Scope Pekerjaan

### Bagian A — Riset Kelayakan Sumber Data (WAJIB dikerjakan & dilaporkan lebih dulu)

Investigasi dan laporkan temuan untuk masing-masing dari 3 indikator:

1. **BI Rate (BI 7-Day Reverse Repo Rate)**
   - Sumber resmi: situs Bank Indonesia (bi.go.id) — cek apakah ada endpoint/API publik, RSS, atau halaman
     terstruktur yang bisa di-scrape secara etis (hormati robots.txt & rate limit).
   - Alternatif: agregator data pihak ketiga yang mempublikasikan BI rate (misal Trading Economics, atau data
     provider lain yang sudah punya free tier) — evaluasi legalitas & keandalan.
   - Cadence update: BI rate berubah di rapat RDG bulanan (~bulanan, kadang tidak berubah berbulan-bulan) — ini
     memengaruhi desain caching, TIDAK butuh polling harian.

2. **Inflasi (Indeks Harga Konsumen / IHK YoY)**
   - Sumber resmi: BPS (bps.go.id) — cek ketersediaan data terstruktur (API, CSV terbuka, atau tabel yang bisa
     di-parse).
   - Cadence: BPS rilis inflasi bulanan (biasanya awal bulan untuk bulan sebelumnya).

3. **Kurs USD/IDR**
   - Ini KEMUNGKINAN BESAR sudah bisa langsung reuse `yfinance` (pair forex `USDIDR=X`) yang sudah dipakai
     project ini untuk data saham — verifikasi ketersediaan & akurasi datanya dulu sebelum asumsi otomatis layak.

**Output riset**: laporan tertulis per indikator — LAYAK (dengan sumber & metode konkret) atau TIDAK LAYAK
(dengan alasan & alternatif, misal "update manual berkala dengan timestamp & sumber jelas" sebagai fallback
kalau tidak ada sumber otomatis yang reliable). **Jangan lanjut ke Bagian B untuk indikator yang belum jelas
kelayakannya** — laporkan dulu ke PM, tunggu keputusan lanjut/skip per indikator (sama seperti W-V13.2 yang
skip 3 tag karena data belum terunifikasi).

### Bagian B — Build (HANYA untuk indikator yang dinyatakan LAYAK di Bagian A)

1. **Modul baru** `modules/macro/indonesia_macro.py` — fetcher untuk tiap indikator yang layak, dengan caching
   sesuai cadence update aslinya (jangan poll harian untuk data yang cuma berubah bulanan — boros & tidak perlu).
2. **Tabel baru** `macro_indicators` di `database/schema.sql` — simpan snapshot historis (bukan cuma nilai
   terkini) supaya bisa ditampilkan sebagai tren beberapa bulan terakhir.
3. **Endpoint baru** `GET /api/macro/indonesia` — nilai terkini + tren historis per indikator yang layak.
4. **Widget "Kondisi Makro"** — tampil di `/portfolio` dan `/advisor`. Style-nya reuse pattern card yang sudah
   ada (dark glassmorphism, konsisten dengan card lain), JANGAN bikin desain baru dari nol.
5. **Integrasi ke AI Advisor Chat** — `PortfolioAdvisorAgent` (`modules/agents/portfolio_advisor_agent.py`,
   sedang dikerjakan ulang di W-V14) diberi konteks makro ini di `context_payload`, supaya chat bisa merujuk
   kondisi BI rate/inflasi/kurs kalau relevan dengan pertanyaan user. **Koordinasikan dengan progress W-V14**
   supaya tidak bentrok — kalau W-V14 belum selesai saat task ini mulai, tetap tambahkan field konteks makro
   ke payload yang sudah ada, jangan bikin jalur terpisah.
6. **Disclaimer eksplisit**: di setiap tempat data makro tampil, sertakan teks tegas bahwa ini informasi
   kondisi ekonomi, BUKAN rekomendasi atau ajakan transaksi — konsisten dengan prinsip produk yang User
   tegaskan (aplikasi tidak berjualan).

## Batasan Keras (Non-Negotiable)

- **Track A tetap kosong**: `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`,
  `modules/market_regime.py` — TIDAK BOLEH berubah.
- **Bagian A wajib selesai & dilaporkan sebelum Bagian B dimulai** — jangan bangun fetcher/tabel/endpoint untuk
  indikator yang kelayakan datanya belum diverifikasi.
- **Tidak ada bahasa rekomendasi transaksi** di UI/chat manapun terkait data makro ini — murni informasional.
- **Caching sesuai cadence asli data** — BI rate & inflasi TIDAK butuh refresh harian, jangan over-engineer
  polling yang tidak perlu.
- **Tidak mengubah data live** saat testing — pakai database terisolasi/fixtures, TIDAK PERNAH langsung ke
  `data/users.db` produksi.
- Task ini FOKUS pada layer data makro. Kategori aset tidak bergerak (Fase 2) dan liabilities/future value
  (Fase 3) BUKAN scope task ini — itu task terpisah menyusul.

## Definition of Done / Checklist

- [ ] Riset kelayakan Bagian A selesai untuk ketiga indikator (BI rate, inflasi, kurs), dilaporkan dengan
      sumber & metode konkret per indikator (LAYAK/TIDAK LAYAK + alasan)
- [ ] Build (Bagian B) HANYA untuk indikator yang dinyatakan LAYAK; indikator yang di-skip dilaporkan jelas
      alasannya (mengikuti pola pelaporan W-V13.2)
- [ ] Endpoint `GET /api/macro/indonesia` mengembalikan nilai terkini + tren historis untuk indikator yang dibangun
- [ ] Widget "Kondisi Makro" tampil di `/portfolio` dan `/advisor`, konsisten visual dengan card lain (bukan desain baru)
- [ ] Konteks makro masuk ke `context_payload` chat agent AI Advisor, terkoordinasi dengan progress W-V14 (tidak bikin jalur duplikat)
- [ ] Disclaimer informasional-bukan-rekomendasi tampil di setiap tempat data makro muncul
- [ ] Caching sesuai cadence data asli (bulanan untuk BI rate/inflasi), bukan polling harian yang tidak perlu
- [ ] `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py` — **tidak berubah**
- [ ] `git status` bersih di branch kerja; testing di database terisolasi, TIDAK PERNAH di live DB
- [ ] `pytest tests/ -v` semua pass (sertakan test baru untuk fetcher, endpoint, dan integrasi context payload)
- [ ] Response ditulis di `docs/tasks/responses/2026-08-20-wv15-macro-economic-context-layer-response.md`, menyertakan raw output `git log --oneline`, `git status`, `git diff --stat`, Track A diff kosong, dan `pytest -v` (ikuti format response W-V13.x yang sudah ada)
- [ ] Response **TIDAK BOLEH** menulis "APPROVED" — siap diverifikasi secara independen oleh PM
