# Task: W-V19 (P2) — Liabilities & Beban Kepemilikan
## (Fase 3a dari Epic "Net Worth Intelligence")

Tanggal dibuka: 2026-08-25
Prioritas: SEDANG
Dibuka oleh: PM (hasil diskusi skema Fase 3 dengan User, 2026-08-25)

## Konteks: Kenapa Task Ini Ada

Epic "Net Worth Intelligence":
- **Fase 1 (W-V15, `APPROVED`)**: Macro Economic Context Layer.
- **Fase 2 (W-V18, `APPROVED`)**: Kategori Aset Tidak Bergerak & Valuasi Manual (`PROPERTY`, `VEHICLE`).
- **Fase 3a (task ini, W-V19)**: Liabilities/Beban Kepemilikan.
- **Fase 3b (belum dibrief, menyusul setelah W-V19 `APPROVED`)**: Future Value Projection.

Saat ini nilai net worth yang ditampilkan aplikasi murni dari nilai ASET (holdings) — tidak
memperhitungkan KEWAJIBAN yang menyertai aset tersebut (misal cicilan KPR untuk properti, cicilan
kendaraan, pajak tahunan/PBB, biaya perawatan). Ini membuat angka net worth terlalu optimis/tidak
akurat untuk aset fisik yang biasanya dibeli dengan utang. Task ini menambahkan pencatatan
liabilities yang ter-link ke holding, supaya net worth bersih (aset dikurangi kewajiban) bisa
dihitung dan ditampilkan.

## Skema yang Sudah Disetujui User (JANGAN diubah tanpa konfirmasi PM)

- **Liabilities dicatat di tabel terpisah**, bukan kolom tambahan di `holdings` — satu holding BOLEH
  punya lebih dari satu liability (misal rumah = MORTGAGE + TAX tahun berjalan).
- **Update saldo liability dilakukan manual oleh user** (mirip pola valuasi manual W-V18) — task ini
  **TIDAK** perlu membangun engine amortisasi otomatis atau ledger histori pembayaran. Field
  `monthly_payment`/`interest_rate`/`due_date` bersifat informasional (untuk estimasi beban bulanan
  & pengingat jatuh tempo), BUKAN untuk kalkulasi otomatis pengurangan saldo. Kalau nanti dibutuhkan
  histori pembayaran, itu task terpisah — jangan dikerjakan sekarang (jaga scope tetap kecil).

## Scope Pekerjaan

### A. Skema Database

1. Tambah enum baru `LiabilityType` di `database/models.py`: `MORTGAGE` (KPR), `VEHICLE_LOAN`
   (kredit kendaraan), `TAX` (pajak/PBB berjalan), `MAINTENANCE` (biaya perawatan/servis besar),
   `OTHER` (lainnya).
2. Tambah tabel baru `liabilities` di `database/schema.sql` (via `CREATE TABLE IF NOT EXISTS`, tidak
   mengubah tabel yang sudah ada — ini lebih aman daripada `ALTER TABLE`):
   ```sql
   CREATE TABLE IF NOT EXISTS liabilities (
       id INTEGER PRIMARY KEY AUTOINCREMENT,
       holding_id INTEGER NOT NULL,
       liability_type TEXT NOT NULL, -- MORTGAGE, VEHICLE_LOAN, TAX, MAINTENANCE, OTHER
       outstanding_balance REAL NOT NULL DEFAULT 0,
       monthly_payment REAL DEFAULT 0,
       interest_rate REAL, -- opsional, % per tahun
       due_date TEXT, -- opsional, tanggal jatuh tempo/akhir tenor
       notes TEXT,
       created_at TEXT DEFAULT CURRENT_TIMESTAMP,
       updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
       FOREIGN KEY (holding_id) REFERENCES holdings(id) ON DELETE CASCADE
   );
   ```
3. Tambah dataclass `LiabilityRecord` di `database/models.py` mengikuti pola dataclass yang sudah
   ada (lihat `AssetRecord`/`TransactionRecord`).

### B. Engine (`modules/portfolio_core/holdings_engine.py` atau modul baru `liability_engine.py` — pilih
sesuai kerapian, jangan campur logic yang tidak berhubungan)

1. `add_liability(holding_id, liability_type, outstanding_balance, monthly_payment=0, interest_rate=None, due_date=None, notes=None, db_path=None)`
2. `update_liability(liability_id, outstanding_balance=None, monthly_payment=None, interest_rate=None, due_date=None, notes=None, db_path=None)` —
   partial update, hanya field yang dikirim yang berubah.
3. `delete_liability(liability_id, db_path=None)`
4. `get_liabilities_for_holding(holding_id, db_path=None)` — daftar liability untuk satu holding.
5. `get_total_liabilities_for_user(user_id, db_path=None)` — total `outstanding_balance` semua
   liability milik user (join lewat holdings → accounts → user_id), untuk dipakai di kalkulasi net
   worth bersih.

### C. Integrasi Net Worth

1. Cari di mana total nilai portofolio/net worth dihitung untuk ditampilkan (kemungkinan di
   `modules/advisor/portfolio_analyzer.py` dan/atau `web_app.py`) — tambahkan angka **"Net Worth
   Bersih"** (total aset − total liabilities) di samping/berdampingan dengan total aset kotor yang
   sudah ada. JANGAN ganti/hapus angka aset kotor yang sudah ada, tambahkan sebagai info baru.
2. Tampilkan total beban bulanan (`sum(monthly_payment)`) sebagai info tambahan opsional (nice-to-have,
   kalau sempat) — bukan bagian wajib Definition of Done.

### D. UI (`templates/portfolio.html`, `templates/advisor_dashboard.html`)

1. Di kartu holding aset fisik (`PROPERTY`/`VEHICLE`, dan `COMMODITY` kalau relevan — misal ada
   kredit untuk beli emas), tambahkan tombol/link **"Kelola Liabilitas"** yang membuka modal berisi:
   - Daftar liability yang sudah ada untuk holding itu (tipe, sisa saldo, cicilan/bulan, catatan)
   - Form tambah liability baru
   - Aksi edit saldo (update manual) dan hapus per liability
2. Tampilkan badge ringkas di kartu holding: misal "Utang: Rp 250jt" kalau holding itu punya
   liability aktif (total `outstanding_balance` > 0).
3. Di `advisor_dashboard.html`, tampilkan "Net Worth Bersih" berdampingan dengan total aset yang
   sudah ada (lihat poin C.1).

## Batasan Keras (Non-Negotiable)

- **Track A tetap kosong**: `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`,
  `modules/market_regime.py` — TIDAK BOLEH berubah.
- **Skema database non-destruktif**: tabel baru via `CREATE TABLE IF NOT EXISTS` di `init_portfolio_db()`
  (jalan otomatis tiap startup, sama seperti tabel-tabel lain) — TIDAK ADA `ALTER TABLE` yang
  diperlukan untuk task ini karena ini tabel baru, bukan kolom baru di tabel lama. Data holdings/
  accounts yang sudah ada TIDAK BOLEH tersentuh.
- **Hapus holding TIDAK BOLEH meninggalkan liability yatim** — pastikan `ON DELETE CASCADE` pada FK
  `holding_id` bekerja (kalau holding dihapus, liability terkait ikut terhapus otomatis).
- **Tidak mengubah data live** saat testing — pakai database terisolasi/fixtures, TIDAK PERNAH
  langsung ke `data/users.db` produksi tanpa migrasi yang sudah diverifikasi test dulu.
- **Jangan bangun ledger histori pembayaran atau engine amortisasi otomatis** — lihat bagian "Skema
  yang Sudah Disetujui User" di atas, ini di luar scope task ini.
- **Fase 3b (Future Value Projection, W-V20) BUKAN scope task ini** — jangan mulai duluan.

## Definition of Done / Checklist

- [ ] Enum `LiabilityType` (`MORTGAGE`, `VEHICLE_LOAN`, `TAX`, `MAINTENANCE`, `OTHER`) ada di `database/models.py`
- [ ] Tabel `liabilities` ada di `database/schema.sql`, dengan FK `ON DELETE CASCADE` ke `holdings.id`
- [ ] Fungsi CRUD liability (`add_liability`, `update_liability`, `delete_liability`,
      `get_liabilities_for_holding`, `get_total_liabilities_for_user`) berfungsi & diuji
- [ ] UI `/portfolio`: bisa tambah/edit/hapus liability per holding via modal "Kelola Liabilitas"
- [ ] Badge "Utang: Rp X" tampil di kartu holding yang punya liability aktif
- [ ] "Net Worth Bersih" (aset − liabilities) tampil di `/advisor` berdampingan dengan total aset kotor
      yang sudah ada (bukan menggantikannya)
- [ ] Hapus holding ikut menghapus liability terkait (cascade delete teruji)
- [ ] `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py` — **tidak berubah**
- [ ] `git status` bersih di branch kerja
- [ ] `pytest tests/ -v` — FULL SUITE, semua pass (kecuali kegagalan jaringan sandbox yang sudah
      terdokumentasi di W-V17/W-V18, itu boleh diabaikan kalau memang sama persis)
- [ ] Response ditulis di `docs/tasks/responses/2026-08-25-wv19-liabilities-beban-kepemilikan-response.md`,
      menyertakan raw output `git log --oneline`, `git status`, `git diff --stat`, Track A diff kosong,
      `pytest -v` (full suite), screenshot before/after
- [ ] Response **TIDAK BOLEH** menulis "APPROVED" — status harus `MENUNGGU VERIFIKASI PM`, siap
      diverifikasi secara independen oleh PM
