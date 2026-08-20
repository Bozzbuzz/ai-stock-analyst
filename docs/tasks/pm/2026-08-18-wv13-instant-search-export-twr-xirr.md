# Task: W-V13 (P1) — Instant Search, Export CSV Transaksi, TWR/XIRR

Status: `TODO`
Ditulis: 2026-08-18
Prioritas: **TINGGI (P1)**
Prasyarat: W-V12.9 — `APPROVED`
Latar belakang: Nota strategis dari Team IDEA (18 Agustus 2026) dibahas bersama PM & C-Level. P1 disetujui
untuk dikerjakan. P2 dan P3 menyusul di task terpisah (`wv13.1`, `wv13.2`). Goal-Based Bucketing (dari nota
tsb) sengaja BELUM dikerjakan — masuk backlog, menyusul setelah P1-P3 selesai.

## Task Breakdown

### W13-1 — Instant Search & Quick Filter Tag di Tabel Multi-Asset Inventory
File: `templates/portfolio.html`
- Tambahkan input search di atas tabel Multi-Asset Inventory, filter live (tanpa reload) berdasarkan
  symbol/nama aset saat user mengetik.
- Tambahkan Quick Filter Tag TAMBAHAN (di luar filter kategori ALL/Equity/dst yang sudah ada):
  - **"Loss-Making"** — filter holding dengan `unrealized_pnl < 0`. Ini feasible langsung dari data yang
    sudah ada, kerjakan.
  - **"Blue Chip" / "Small Cap" / "High Yield"** — SEBELUM implementasi, cek dulu apakah data pendukungnya
    (market cap tier, dividend yield per holding) tersedia reliable dari sumber data yang sudah ada
    (yfinance `info` dict, cache Track A). **Kalau data TIDAK tersedia/tidak reliable, JANGAN dipaksakan
    — laporkan ke PM di response, skip tag tsb untuk fase ini** daripada menampilkan kategorisasi yang
    salah/menyesatkan ke user.
- Kriteria selesai: search box memfilter tabel secara real-time; tag "Loss-Making" berfungsi akurat; tag
  lain diimplementasi HANYA jika datanya reliable (dilaporkan jelas kalau ada yang di-skip beserta alasan).

### W13-2 — Export CSV Riwayat Transaksi
File: `templates/portfolio.html`, tab History (dari W-V12.4)
- Tambahkan tombol "Export CSV" di tab History (Transaction History) yang sudah ada.
- Generate file CSV berisi seluruh riwayat transaksi user (tanggal, tipe, aset, qty, harga, jumlah, fee,
  pajak) — untuk kebutuhan pelaporan pajak/SPT pribadi user.
- Bisa full client-side (generate CSV dari data yang sudah di-fetch di tab History) — tidak perlu endpoint
  backend baru kalau data yang dibutuhkan sudah lengkap di response `/api/portfolio/v10/transactions`.
- Kriteria selesai: klik Export CSV men-download file valid yang bisa dibuka Excel, datanya lengkap &
  akurat dibandingkan tab History yang tampil di layar.

### W13-3 — Metrik Time-Weighted Return (TWR) & Money-Weighted Return (XIRR)
File: `modules/performance/return_metrics.py` (baru), `web_app.py`, `templates/portfolio.html`

**Definisi yang WAJIB dipakai (supaya hasilnya benar secara finansial, bukan cuma "ada angka"):**
- **XIRR (Money-Weighted Return)**: hitung berdasarkan SELURUH arus kas EKSTERNAL portofolio (transaksi
  `DEPOSIT` = arus kas keluar/negative dari sudut pandang investor pada tanggal tsb, `WITHDRAWAL` = arus
  kas masuk/positive), ditambah nilai total portofolio SAAT INI sebagai arus kas terakhir (positive) pada
  tanggal hari ini. **JANGAN masukkan transaksi BUY/SELL internal** (itu bukan arus kas masuk/keluar
  portofolio, cuma perpindahan antar aset di dalam portofolio yang sama).
- **TWR (Time-Weighted Return)**: hitung return per sub-periode di antara setiap kejadian arus kas
  eksternal (pakai data `portfolio_snapshots` yang sudah ada — snapshot dual sudah tercipta konsisten
  sejak W-V12.9), lalu geometric-link semua sub-periode return jadi satu angka TWR total. TWR TIDAK
  terpengaruh timing setor/tarik (lebih representatif untuk menilai skill investasi murni), sementara
  XIRR terpengaruh timing (lebih representatif "uang saya benar-benar tumbuh berapa persen").
- Tampilkan KEDUANYA berdampingan di UI dengan label jelas + tooltip singkat penjelasan bedanya (supaya
  user tidak bingung kenapa 2 angka return berbeda).
- **WAJIB verifikasi dengan kasus uji yang bisa dicocokkan manual** — mis. buat skenario 2-3 arus kas
  sederhana, hitung XIRR manual pakai Excel/kalkulator finansial, cocokkan dengan hasil kode. Sertakan
  kasus uji ini di test suite dengan assertion angka pasti (toleransi kecil untuk floating point, mis.
  ±0.01%).
- Kriteria selesai: TWR dan XIRR tampil di halaman Portfolio, hasilnya bisa diverifikasi manual untuk
  skenario sederhana, dan berbeda secara masuk akal dari sekadar "(Value Now - Value Awal) / Value Awal"
  ketika ada setor/tarik di tengah periode.

## Definition of Done — Fase W-V13

- [ ] Instant search berfungsi real-time di tabel holdings
- [ ] Tag "Loss-Making" berfungsi akurat; tag Blue Chip/Small Cap/High Yield diimplementasi HANYA jika data
      reliable, atau dilaporkan sebagai di-skip dengan alasan jelas
- [ ] Export CSV riwayat transaksi berfungsi, data lengkap & akurat
- [ ] TWR dan XIRR dihitung dengan metodologi yang benar (arus kas eksternal only untuk XIRR, geometric-link
      sub-periode untuk TWR), diverifikasi dengan kasus uji manual
- [ ] `modules/scoring.py`, `risk.py`, `recommendation.py`, `market_regime.py` — **tidak berubah**
- [ ] `git status` bersih di `main`; SEMUA testing pakai database terisolasi, TIDAK PERNAH memutasi
      `data/users.db` live
- [ ] `pytest tests/ -v` semua pass, dengan test case XIRR/TWR yang assertion-nya dicocokkan manual
- [ ] Response ditulis di `docs/tasks/responses/2026-08-18-wv13-instant-search-export-twr-xirr-response.md`
      mengikuti format `docs/tasks/responses/README.md`, sertakan raw output git log/status/diff --stat/pytest -v.
      Response TIDAK BOLEH menulis "APPROVED" — itu wewenang PM.
