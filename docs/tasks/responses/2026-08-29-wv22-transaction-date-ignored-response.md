# Response Task: W-V22 — `transaction_date` dari User Diabaikan Total oleh Backend, Merusak TWR/XIRR

- **Task ID**: W-V22
- **Status**: `MENUNGGU VERIFIKASI PM`
- **Tanggal Pengerjaan**: 2026-08-29
- **Brief Task**: `docs/tasks/pm/2026-08-29-wv22-transaction-date-ignored.md`

---

## 1. Ringkasan Eksekutif & Akar Masalah

### Akar Masalah
Pada endpoint `POST /api/portfolio/v10/transactions/add` di `web_app.py`, payload JSON request diekstrak untuk `symbol`, `price`, `quantity`, `amount`, `notes`, dan lain-lain, namun parameter `transaction_date` sama sekali **tidak diekstrak** dari `request.json` dan **tidak diteruskan** ke fungsi `record_transaction()` di `modules/transactions/models.py`.

Akibatnya:
1. Meskipun fungsi `record_transaction()` dan skema database SQLite `transactions` sudah memiliki parameter dan kolom `transaction_date` dengan fallback `COALESCE(?, CURRENT_TIMESTAMP)`, nilai parameter selalu `None` sehingga database selalu mengisi waktu saat request dieksekusi (`CURRENT_TIMESTAMP`).
2. Transaksi historis (seperti backdate deposit atau buy saham di masa lalu via form) kehilangan tanggal aslinya.
3. Saat `modules/performance/return_metrics.py` menghitung metrik imbal hasil XIRR/TWR via `calculate_user_return_metrics()`, seluruh arus kas terdeteksi jatuh pada hari yang sama (selisih hari = 0), memicu fallback imbal hasil sederhana non-annualized dan merusak kalkulasi XIRR / TWR.

---

## 2. Solusi & Perubahan Kode

1. **Ekstraksi & Validasi `transaction_date` di `web_app.py` (`api_v10_add_transaction`)**:
   - Membaca `raw_tx_date = data.get('transaction_date')`.
   - **Jika kosong / `None` / whitespace**: Mengirimkan `None` ke `record_transaction()`, sehingga database menggunakan `CURRENT_TIMESTAMP` (kompatibilitas backward terjaga).
   - **Jika diisi**:
     - Memvalidasi format tanggal (ISO `YYYY-MM-DD` atau datetime ISO). Jika format tidak valid (misal: `"not-a-date"`, `"2025-02-31"`, `"2025/01/01"`), endpoint mereturn HTTP `400 Bad Request` dengan pesan: `{"error": "Format transaction_date tidak valid. Gunakan format YYYY-MM-DD."}`.
     - Memvalidasi tanggal masa depan: Jika tanggal transaksi lebih besar dari hari ini (`today`), endpoint menolak dengan HTTP `400 Bad Request` dan pesan: `{"error": "Tanggal transaksi tidak boleh di masa depan."}`.
     - Meneruskan `transaction_date=transaction_date` ke pemanggilan `record_transaction()`.

2. **Verifikasi Endpoint Terkait Lainnya**:
   - `modules/transactions/engine.py` sudah mendukung ekstraksi `transaction_date = tx_data.get("transaction_date")` dan meneruskannya ke `record_transaction`.
   - `GET /api/portfolio/v10/transactions` mengurutkan transaksi berdasarkan `transaction_date` atau `created_at` secara menurun (descending).
   - Modul kalkulasi `modules/performance/return_metrics.py` dan `modules/performance/tax_summary.py` sudah membaca `tx.get("transaction_date")` dengan benar.

---

## 3. Hasil Pengujian Unit & Integrasi

Dibuat suite pengujian baru di `tests/test_wv22_transaction_date.py` dengan 5 skenario komprehensif:
1. `test_transaction_date_persisted_custom`: Menambahkan transaksi BUY dengan `transaction_date="2024-05-15"`, memverifikasi payload response dan endpoint `GET /api/portfolio/v10/transactions` mengembalikan tanggal tersebut.
2. `test_transaction_date_default_when_omitted`: Memverifikasi ketika `transaction_date` diabaikan atau `None`, tanggal transaksi otomatis terisi tanggal hari ini (`today`).
3. `test_transaction_date_invalid_formats_rejected`: Memverifikasi berbagai format tanggal salah/invalid (`"not-a-date"`, `"2025/01/01"`, `"01-01-2025"`, `"2025-02-31"`, dll) ditolak dengan HTTP 400.
4. `test_transaction_date_future_date_rejected`: Memverifikasi tanggal masa depan (`today + 10 hari`) ditolak dengan HTTP 400.
5. `test_backdated_deposit_affects_xirr_accurately`: Memverifikasi deposit yang di-backdate ke `2024-01-01` (~2.65 tahun lalu) menghasilkan XIRR terannualisasi ~34.5%, secara matematis jauh lebih rendah daripada simple return non-annualized (+120%), membuktikan bahwa rentang waktu historis kini diperhitungkan dengan akurat oleh XIRR solver.

### Hasil Eksekusi Suite Baru:
```
============================= test session starts =============================
platform win32 -- Python 3.14.6, pytest-9.1.1, pluggy-1.6.0 -- C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST\venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST
collecting ... collected 5 items

tests/test_wv22_transaction_date.py::test_transaction_date_persisted_custom PASSED [ 20%]
tests/test_wv22_transaction_date.py::test_transaction_date_default_when_omitted PASSED [ 40%]
tests/test_wv22_transaction_date.py::test_transaction_date_invalid_formats_rejected PASSED [ 60%]
tests/test_wv22_transaction_date.py::test_transaction_date_future_date_rejected PASSED [ 80%]
tests/test_wv22_transaction_date.py::test_backdated_deposit_affects_xirr_accurately PASSED [100%]

======================== 5 passed, 1 warning in 46.69s ========================
```

### Hasil Eksekusi Seluruh Test Suite Proyek (Full Suite):
```
================= 149 passed, 1 warning in 437.80s (0:07:17) ==================
```

---

## 4. Verifikasi Integritas Track A

Sesuai aturan ketat `AGENTS.md`, dilakukan pemeriksaan `git diff --stat` terhadap 4 file Track A:
```bash
git diff --stat modules/scoring.py modules/risk.py modules/recommendation.py modules/market_regime.py
```
**Output**: `(kosong / 0 baris berubah)` — Terbukti Track A tidak tersentuh sama sekali.

---

## 5. Raw Output

### `git status`
```
On branch main
Your branch is up to date with 'origin/main'.

Changes not staged for commit:
  (use "git add <file>..." to update what will be committed)
  (use "git restore <file>..." to discard changes in working directory)
	modified:   docs/tasks/STATUS.md
	modified:   web_app.py

Untracked files:
  (use "git add <file>..." to include in what will be committed)
	docs/tasks/responses/2026-08-29-wv22-transaction-date-ignored-response.md
	tests/test_wv22_transaction_date.py
```

### `git diff --stat`
```
 docs/tasks/STATUS.md |  5 +++--
 web_app.py           | 29 +++++++++++++++++++++++++++++
 2 files changed, 32 insertions(+), 2 deletions(-)
```

### `git log -n 3`
```
commit 20f88621cef55826a61730caacc0322d882c8988
Merge: ab7b976 05fdc43
Author: Bozzbuzz <127430338+Bozzbuzz@users.noreply.github.com>
Date:   Sat Aug 29 21:32:51 2026 +0700

    Merge pull request #23 from Bozzbuzz/claude/ai-advisor-page-improvement-a581tg
    
    docs: Buka W-V22 — transaction_date diabaikan backend, merusak TWR/XIRR

commit 05fdc43e755d6c97c91a593678ec2198431d028d
Author: Claude <noreply@anthropic.com>
Date:   Sat Aug 29 14:32:31 2026 +0000

    docs: Buka W-V22 (transaction_date diabaikan backend, merusak TWR/XIRR) — temuan audit mendalam

commit ab7b976aa88f4bd858a73027b4d5467a8f35380f
Merge: 9842c39 5fdfb83
Author: Bozzbuzz <127430338+Bozzbuzz@users.noreply.github.com>
Date:   Sat Aug 29 07:18:58 2026 +0700

    Merge pull request #22 from Bozzbuzz/claude/ai-advisor-page-improvement-a581tg
```
