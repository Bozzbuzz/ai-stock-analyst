# Task: W-V22 (TINGGI) — `transaction_date` dari User Diabaikan Total oleh Backend, Merusak TWR/XIRR

Tanggal dibuka: 2026-08-29
Prioritas: TINGGI (bug akurasi kalkulasi finansial + fitur UI yang sepenuhnya tidak berfungsi)
Dibuka oleh: PM (ditemukan lewat audit fungsional mendalam per sub-fitur, bukan laporan User)

## Konteks: Kenapa Task Ini Ada

PM melanjutkan audit fungsional proaktif (setelah W-V21) dengan menguji sub-fitur Portfolio secara
matematis: TWR/XIRR, rebalancer, dividend calendar, tax breakdown. Ditemukan bug nyata di endpoint
`POST /api/portfolio/v10/transactions/add`.

## Bug yang Ditemukan (dengan Bukti Reproduksi)

`templates/portfolio.html` punya 2 tempat yang mengirim field `transaction_date` ke
`/api/portfolio/v10/transactions/add`:
1. Form "Tambah Aset (BUY)" — field UI **"Tanggal Beli (Opsional)"** (baris ~1830:
   `transaction_date: buyDate`).
2. Modal "Catat Dividen/Bunga/Kupon" (baris ~2644: `transaction_date: date`).

Tapi di `web_app.py`, endpoint `api_v10_add_transaction()` (baris ~981-996) **TIDAK PERNAH membaca
`data.get('transaction_date')` sama sekali** — field ini hilang begitu saja dari body request, dan
`record_transaction()` (yang sebenarnya SUDAH mendukung parameter `transaction_date`, lihat
`modules/transactions/models.py` baris ~25) dipanggil TANPA parameter itu, sehingga selalu jatuh ke
default (waktu server saat request diproses / "sekarang").

**Reproduksi PM** (via API, user sungguhan, database live-isolated-test):
```
POST /api/portfolio/v10/transactions/add
{"account_id": 13, "transaction_type": "DEPOSIT", "amount": 100000000,
 "transaction_date": "2025-01-01"}
→ transaction tersimpan dengan transaction_date = "2026-08-29 14:28:23" (HARI INI, waktu request),
  BUKAN "2025-01-01" yang dikirim.
```

**Dampak nyata yang PM buktikan lewat kalkulasi TWR/XIRR** (`/api/portfolio/v10/returns`):
- Skenario: deposit Rp 100.000.000 "tercatat" tanggal 2025-01-01 (~1.6 tahun lalu jika field
  tanggal berfungsi), nilai portofolio saat ini Rp 112.500.001 (+12.5% total gain).
- Karena SEMUA transaksi (termasuk deposit) sebenarnya tersimpan dengan timestamp HARI INI (bukan
  2025-01-01), `solve_xirr()` di `modules/performance/return_metrics.py` mendeteksi `days[-1] == 0`
  (semua cash flow di hari yang sama) dan jatuh ke fallback non-annualized:
  `(total_inflow - total_outflow) / total_outflow` — hasilnya XIRR = TWR = 12.5% flat, PADAHAL
  seharusnya XIRR annualized untuk periode ~1.6 tahun jauh LEBIH RENDAH dari 12.5% (return TIDAK
  bisa dianggap "per tahun" kalau periode invesasinya lebih dari 1 tahun dan return totalnya cuma
  12.5%).
- Ini bukan bug di `solve_xirr()` itu sendiri (algoritmanya sudah benar & terverifikasi lewat unit
  test manual di `tests/test_portfolio_v13.py`) — akar masalahnya murni di endpoint yang membuang
  input tanggal user.

**Dampak turunan lain** (belum diverifikasi detail oleh PM, tapi logikanya jelas terancam sama):
- Dividend/Income Calendar (`/api/portfolio/v10/income-calendar`) dan Annual Tax/Cost Breakdown
  (`/api/portfolio/v10/tax-summary`) mengelompokkan transaksi berdasarkan `transaction_date` untuk
  bucket bulanan/`tax_year` — kalau user mencoba mencatat dividen yang diterima tahun lalu (misal
  untuk keperluan pelaporan pajak tahun sebelumnya), transaksi itu akan salah masuk ke tahun/bulan
  SAAT INI, bukan tahun/bulan yang sebenarnya terjadi.
- Riwayat transaksi & Export CSV akan menampilkan tanggal yang salah untuk SEMUA transaksi
  historis yang sengaja di-backdate oleh user.

## Scope Pekerjaan

1. Di `web_app.py`, fungsi `api_v10_add_transaction()`: tambahkan `transaction_date =
   data.get('transaction_date')` (boleh `None`/kosong → default ke sekarang, konsisten dengan
   perilaku `record_transaction()` saat ini), lalu teruskan sebagai parameter
   `transaction_date=transaction_date` ke pemanggilan `record_transaction(...)`.
2. **Validasi format**: pastikan string tanggal yang dikirim frontend (format `YYYY-MM-DD` dari
   `<input type="date">`) valid sebelum diteruskan — kalau format tidak valid, kembalikan pesan error
   yang jelas (400), JANGAN diam-diam ganti ke sekarang atau menyebabkan `ValueError` yang bocor
   sebagai 500. Cek juga apakah `record_transaction()` mengharapkan format string tertentu (mis.
   ISO date `YYYY-MM-DD` vs full timestamp) — konsistenkan dengan cara kolom `transaction_date`
   dipakai di tempat lain (`solve_xirr`, income calendar, tax summary) yang tampaknya mem-parsing
   sebagai `date`, bukan `datetime` lengkap.
3. **Cek juga endpoint terkait** untuk pola yang sama (apakah ada endpoint lain yang menerima field
   tanggal dari user tapi diam-diam mengabaikannya) — minimal cek `/api/portfolio/v10/holdings/edit`
   (W-V12.3, ada input tanggal terkait riwayat transaksi edit) untuk memastikan tidak ada
   duplikat masalah yang sama.
4. **Jangan izinkan tanggal di masa depan** untuk transaksi baru (validasi masuk akal: kalau
   `transaction_date` yang dikirim lebih besar dari tanggal hari ini, tolak dengan pesan error
   jelas) — supaya tidak ada cara membuat transaksi "masa depan" yang bisa merusak kalkulasi TWR/XIRR
   dari sisi lain.

## Batasan Keras (Non-Negotiable)

- **Track A tetap kosong**: `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`,
  `modules/market_regime.py` — TIDAK BOLEH berubah.
- **Jangan ubah algoritma `solve_xirr()`/`calculate_user_return_metrics()`** — algoritma itu sendiri
  sudah benar dan sudah punya unit test manual yang lolos; fix HARUS di titik endpoint yang membuang
  input, bukan di algoritma perhitungannya.
- **Tidak mengubah data live** saat testing — pakai database terisolasi/fixtures.
- **Tidak boleh mengubah transaksi historis yang SUDAH ada di `data/users.db`** — fix ini hanya
  berlaku untuk transaksi BARU yang dibuat setelah fix, jangan buat migrasi yang mengubah
  `transaction_date` transaksi lama (yang mungkin memang sengaja "sekarang" karena user memang input
  real-time).

## Definition of Done / Checklist

- [ ] `api_v10_add_transaction()` membaca & meneruskan `transaction_date` dari request body ke
      `record_transaction()`
- [ ] Validasi format tanggal (400 jelas untuk format tidak valid, bukan 500 atau silent fallback)
- [ ] Validasi tanggal tidak boleh di masa depan
- [ ] Endpoint lain yang menerima tanggal dari user (kalau ada) dicek tidak punya masalah serupa
- [ ] Test baru: kirim `transaction_date` custom (mis. 1 tahun lalu) via API, ambil transaksi
      kembali via `/api/portfolio/v10/transactions`, buktikan `transaction_date` yang tersimpan
      SAMA PERSIS dengan yang dikirim (bukan waktu request)
- [ ] Test baru: buktikan `/api/portfolio/v10/returns` menghasilkan XIRR yang BERBEDA dari simple
      return (%) ketika deposit di-backdate lebih dari 1 tahun dengan gain tertentu — buktikan
      annualized rate-nya masuk akal secara matematis (lebih rendah dari total return kalau period
      > 1 tahun)
- [ ] `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py`
      — tidak berubah
- [ ] `git status` bersih di branch kerja
- [ ] `pytest tests/ -v` — FULL SUITE, semua pass (kecuali kegagalan jaringan sandbox yang sudah
      terdokumentasi, itu boleh diabaikan kalau memang sama persis)
- [ ] Response ditulis di `docs/tasks/responses/2026-08-29-wv22-transaction-date-ignored-response.md`,
      menyertakan raw output `git log --oneline`, `git status`, `git diff --stat`, Track A diff kosong,
      `pytest -v` (full suite), dan bukti reproduksi bug SEBELUM fix + bukti sudah benar SESUDAH fix
- [ ] Response **TIDAK BOLEH** menulis "APPROVED" — status harus `MENUNGGU VERIFIKASI PM`, siap
      diverifikasi secara independen oleh PM
