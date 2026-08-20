# Task: W-V11 — Multi-Account & Data Import

Status: `TODO`
Ditulis: 2026-08-16
Prasyarat: W-V10.5 Transaction & P&L Engine — `APPROVED` (diverifikasi independen 2026-08-16)

## Sebelum Mulai — Aturan Wajib (pelajaran dari W-V10)

- **Satu commit = satu topik.** Jangan `git add -A`/`git add .`. Staging harus selektif per file.
- Mulai dari kondisi `main` saat ini (HEAD `ffa0677` atau setelahnya, tanpa perubahan pada file Track A).
- Jangan sentuh `modules/scoring.py`/`risk.py`/`recommendation.py`/`market_regime.py` di task ini.
- Pastikan `git status` menunjukkan hanya file baru/yang dimodifikasi di folder `modules/transactions/`, `data/ingestion/`, `tests/` — bukan file runtime cache/logs/db.

## Tujuan Fase Ini

Memungkinkan user untuk mengimpor data transaksi historis dari berbagai format (CSV, Excel, PDF) dan menyiapkan kerangka untuk integrasi API broker/bank di masa depan, tanpa mengaktifkan koneksi live sebelum clearance legal.

## Task Breakdown

### W11-1 — Penguatan Model Multi-Account
File: `modules/portfolio/account.py` (review & perluas dari W-V10)
- Uji model account dengan skenario nyata: 1 user, 2 akun sekuritas berbeda (BCA Sekuritas + Mandiri Sekuritas) + 1 crypto exchange + 1 bank/deposito + 1 physical asset (emas) — pastikan tidak ada asumsi tersembunyi.
- Tambahkan field yang mungkin belum ada: `account_number` (untuk pencocokan saat import), `last_synced_at`.
- Kriteria selesai: skenario 5-akun di atas bisa dibuat dan masing-masing menyimpan holdings terpisah dengan benar.

### W11-2 — Import CSV
File: `data/ingestion/csv/importer.py`
- Support mapping kolom fleksibel (header CSV broker berbeda-beda) — sediakan template mapping default untuk 1-2 sekuritas populer, dengan cara menambah mapping baru tanpa ubah kode inti.
- Setiap baris CSV menjadi satu transaction record, diproses lewat Transaction Engine (Task W10.5-1) — jangan tulis logika duplikat.
- Preview sebelum commit: tampilkan hasil parsing ke user untuk dikonfirmasi sebelum benar-benar disimpan ke database.
- Kriteria selesai: import file CSV contoh (campuran BUY/SELL/DIVIDEND) menghasilkan transaksi & holdings yang benar.

### W11-3 — Import Excel
File: `data/ingestion/excel/importer.py`
- Reuse sebagian besar logika dari W11-2 (CSV) karena struktur datanya mirip — pertimbangkan satu modul parsing bersama dengan adapter berbeda untuk CSV vs Excel.
- Kriteria selesai: import file Excel contoh menghasilkan hasil yang sama seperti CSV berisi data setara.

### W11-4 — PDF Statement Parser / OCR
File: `data/ingestion/pdf/parser.py`
- Mulai dari PDF berbasis teks (bukan hasil scan gambar) dengan text-extraction biasa; OCR penuh untuk PDF hasil scan bisa jadi task terpisah di masa depan.
- **WAJIB ada langkah review manual oleh user sebelum data ter-commit** — parser PDF rawan salah baca (angka, tanggal, jenis transaksi tertukar).
- Log/tandai baris yang gagal di-parse dengan confidence rendah, jangan diam-diam diabaikan atau ditebak.
- Kriteria selesai: untuk minimal 1 format statement PDF nyata, parser berhasil ekstrak transaksi dengan tingkat akurasi yang terdokumentasi.

### W11-5 — Framework Ingestion API (generik, belum live)
File: `data/ingestion/api/base_provider.py` (interface/abstract class)
- Desain interface generik (fetch_transactions, fetch_balances, dst.) yang bisa diimplementasikan provider spesifik nanti tanpa mengubah Transaction Engine.
- **JANGAN integrasikan API broker/bank/exchange sungguhan sebelum validasi legal, security, privacy, dan data licensing selesai** — sesuai catatan C-Level.
- Interface bisa diimplementasikan dengan provider dummy/mock untuk membuktikan arsitektur bekerja, tanpa koneksi sungguhan.
- Kriteria selesai: interface bisa diimplementasikan dengan provider dummy tanpa error.

### W11-6 — Restrukturisasi Folder Ingestion
File: `data/ingestion/{api,csv,excel,pdf,email}/`
- Buat struktur folder sesuai section 19 dokumen C-Level.
- Buat folder `data/ingestion/email/` sebagai placeholder kosong dengan catatan 'fase lanjutan, belum dikerjakan' — jangan diimplementasikan sekarang.
- Kriteria selesai: struktur folder sesuai target arsitektur, memudahkan navigasi untuk developer baru.

### W11-7 (BACKLOG, bukan untuk fase ini) — Email Ingestion
- Ini fase lanjutan per keputusan C-Level. Cukup catat sebagai backlog, jangan dialokasikan waktu di fase W-V11.

## Definition of Done — Fase W-V11

- [ ] User bisa punya banyak account lintas jenis institusi tanpa batasan tersembunyi
- [ ] Import CSV dan Excel berfungsi dengan preview-before-commit
- [ ] Import PDF berfungsi untuk minimal 1 format statement nyata, dengan tingkat akurasi terdokumentasi dan langkah review manual
- [ ] Framework API ingestion siap menerima provider baru, tapi TIDAK ada integrasi live ke broker/bank/exchange sungguhan sebelum clearance legal
- [ ] Semua data yang diimpor diproses lewat Transaction Engine yang sama dari W-V10.5 (tidak ada jalur pemrosesan duplikat)
- [ ] `modules/scoring.py`, `risk.py`, `recommendation.py`, `market_regime.py` — **tidak berubah** (verifikasi dengan `git diff ffa0677..HEAD -- modules/scoring.py modules/risk.py modules/recommendation.py modules/market_regime.py` harus kosong)
- [ ] `git status` bersih di `main` (hanya file baru/diubah di ingestion/tests, bukan cache/logs/db runtime)
- [ ] Response ditulis di `docs/tasks/responses/2026-08-16-wv11-multi-account-import-response.md` mengikuti format `docs/tasks/responses/README.md`, sertakan output mentah git log/status/diff --stat/pytest -v
