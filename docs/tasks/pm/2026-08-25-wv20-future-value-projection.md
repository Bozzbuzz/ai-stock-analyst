# Task: W-V20 (P2) — Future Value Projection
## (Fase 3b dari Epic "Net Worth Intelligence")

Tanggal dibuka: 2026-08-25
Prioritas: SEDANG
Dibuka oleh: PM (lanjutan kesepakatan skema Fase 3 dengan User, 2026-08-25)

## Konteks: Kenapa Task Ini Ada

Epic "Net Worth Intelligence":
- **Fase 1 (W-V15, `APPROVED`)**: Macro Economic Context Layer.
- **Fase 2 (W-V18, `APPROVED`)**: Kategori Aset Tidak Bergerak & Valuasi Manual.
- **Fase 3a (W-V19, `APPROVED`)**: Liabilities & Beban Kepemilikan.
- **Fase 3b (task ini, W-V20)**: Future Value Projection.

Ini fase TERAKHIR dari epic Net Worth Intelligence. Tujuannya: user bisa lihat proyeksi kasar nilai
aset tidak bergerak mereka (properti, kendaraan, logam mulia) beberapa tahun ke depan, memakai asumsi
tingkat pertumbuhan/depresiasi per kategori — bukan prediksi presisi, tapi alat bantu perencanaan
kasar (rule of thumb), dengan disclaimer yang jelas bahwa ini estimasi generik.

## Skema yang Sudah Disetujui User (JANGAN diubah tanpa konfirmasi PM)

- Proyeksi pakai **default rate pertumbuhan/depresiasi otomatis per kategori aset**, dan user **bisa
  override** rate itu per-holding kalau mereka punya asumsi sendiri yang lebih akurat.

## Batasan Scope (keputusan PM, disebutkan di sini eksplisit — tanyakan PM dulu kalau Team IDEA
merasa perlu menyimpang)

1. **HANYA berlaku untuk aset fisik/statis**: `PROPERTY`, `VEHICLE`, `COMMODITY` (kategori yang sama
   dengan W-V18). **TIDAK berlaku** untuk `EQUITY`, `CRYPTO`, `FOREX`, `DEPOSIT` — kategori-kategori
   itu sudah punya mekanisme valuasi/return sendiri (harga live, Track A scoring/fair value, W-V10.5
   transaction interest engine) dan proyeksi generik di sini akan tumpang tindih/bertentangan dengan
   itu. Jangan sentuh Track A atau logic EQUITY/CRYPTO/FOREX/DEPOSIT sama sekali di task ini.
2. **Liabilities TIDAK diproyeksikan** — asumsikan `outstanding_balance` liability tetap konstan
   (tidak ada simulasi amortisasi/pembayaran cicilan di masa depan). "Proyeksi Net Worth" = (total
   nilai aset fisik terproyeksi + nilai aset lain apa adanya saat ini) − (total liabilities SAAT INI,
   tidak berubah). Ini konsisten dengan keputusan W-V19 untuk tidak membangun engine amortisasi.
3. Formula proyeksi: compound growth sederhana —
   `projected_value = current_value * (1 + annual_rate) ** years`. Tidak perlu model yang lebih
   canggih (tidak perlu Monte Carlo, tidak perlu inflasi-adjusted, dll) — ini rule-of-thumb tool, bukan
   financial modeling engine.

## Scope Pekerjaan

### A. Default Rate per Kategori

1. Tetapkan konstanta default annual rate per `AssetClass` (taruh di `modules/portfolio_core/` yang
   relevan, misal `future_value_engine.py` baru):
   - `PROPERTY`: **+5.0% / tahun** (estimasi apresiasi properti Indonesia jangka panjang — generik,
     BUKAN spesifik lokasi)
   - `VEHICLE`: **-12.0% / tahun** (estimasi depresiasi kendaraan rata-rata)
   - `COMMODITY`: **+6.0% / tahun** (estimasi apresiasi emas/logam mulia jangka panjang)
   - Sertakan komentar jelas di kode bahwa angka-angka ini adalah **estimasi generik untuk rule-of-
     thumb, bukan riset pasar presisi** — akan ditampilkan dengan disclaimer yang sama di UI (lihat
     bagian C).
2. Tambah kolom baru `holdings.custom_annual_growth_rate REAL` (nullable) via migrasi non-destruktif
   `ALTER TABLE ADD COLUMN` di `database/db.py` (`init_portfolio_db()`, ikuti pola persis `last_valued_at`
   di W-V18 — idempotent, dibungkus `try/except sqlite3.OperationalError: pass`). NULL berarti "pakai
   default kategori", diisi angka berarti user override.

### B. Engine (modul baru, misal `modules/portfolio_core/future_value_engine.py`)

1. `get_default_growth_rate(asset_class: str) -> float` — return default rate per kategori (dari
   konstanta di atas), atau `0.0` untuk kategori di luar scope (EQUITY/CRYPTO/FOREX/DEPOSIT — TIDAK
   diproyeksikan, current_value dibawa apa adanya).
2. `calculate_projected_value(current_value: float, annual_rate: float, years: int) -> float` — compound
   growth formula di atas.
3. `set_custom_growth_rate(holding_id: int, rate: Optional[float], db_path=None)` — set/clear
   `custom_annual_growth_rate` untuk satu holding (pass `None` untuk kembali ke default kategori).
4. `get_holding_projection(holding_id: int, years_list: List[int] = [1, 5, 10, 20], db_path=None) -> Dict` —
   return proyeksi nilai holding itu untuk tiap horizon tahun di `years_list`, pakai
   `custom_annual_growth_rate` kalau ada, kalau tidak pakai default kategori.
5. `get_portfolio_net_worth_projection(user_id: int, years: int, db_path=None) -> Dict` — proyeksi
   Net Worth agregat user: jumlahkan nilai terproyeksi SEMUA holding fisik (`PROPERTY`/`VEHICLE`/
   `COMMODITY`) + nilai APA ADANYA (tanpa proyeksi) holding lain + cash, dikurangi total liabilities
   SAAT INI (dari `get_total_liabilities_for_user()`, W-V19 — tidak diproyeksikan).

### C. UI

1. Di `/portfolio`, pada kartu/baris holding aset fisik (`PROPERTY`/`VEHICLE`/`COMMODITY`), tambahkan
   tombol/badge kecil "Proyeksi Nilai" yang menampilkan tabel ringkas 1/5/10/20 tahun ke depan (mirip
   pola modal "Kelola Liabilitas" W-V19 — modal terpisah, jangan bikin tabel utama makin padat). Modal
   ini juga menyediakan input untuk override rate (`custom_annual_growth_rate`) via
   `set_custom_growth_rate()`.
2. **WAJIB tampilkan disclaimer eksplisit** di modal ini, misal: *"Proyeksi ini estimasi kasar berbasis
   asumsi rate tetap, BUKAN prediksi finansial akurat. Nilai aktual bisa sangat berbeda tergantung
   kondisi pasar."* — jangan biarkan angka proyeksi tampil tanpa disclaimer ini, supaya user tidak
   salah kira ini rekomendasi finansial pasti.
3. Di `/advisor`, tambahkan SATU info tambahan (bukan mengganti yang sudah ada dari W-V19): "Proyeksi
   Net Worth (10 Tahun): Rp X" berdampingan dengan "Net Worth Bersih" yang sudah ada, dengan disclaimer
   singkat yang sama.

## Batasan Keras (Non-Negotiable)

- **Track A tetap kosong**: `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`,
  `modules/market_regime.py` — TIDAK BOLEH berubah.
- **Jangan sentuh logic EQUITY/CRYPTO/FOREX/DEPOSIT** — proyeksi HANYA untuk `PROPERTY`/`VEHICLE`/
  `COMMODITY`, sesuai batasan scope di atas.
- **Jangan proyeksikan liabilities** — outstanding_balance liability dianggap konstan, tidak ada
  simulasi amortisasi.
- **Skema database non-destruktif**: kolom baru `holdings.custom_annual_growth_rate` via `ALTER TABLE
  ADD COLUMN` idempotent, ikuti pola persis W-V18 (`last_valued_at`). Data holdings/liabilities yang
  sudah ada TIDAK BOLEH tersentuh.
- **Disclaimer wajib tampil** di setiap tempat angka proyeksi ditampilkan — lihat bagian C.2.
- **Tidak mengubah data live** saat testing — pakai database terisolasi/fixtures, TIDAK PERNAH
  langsung ke `data/users.db` produksi tanpa migrasi yang sudah diverifikasi test dulu.
- Ini adalah **fase terakhir** dari epic Net Worth Intelligence — tidak ada Fase 4 yang direncanakan
  setelah ini kecuali dibuka ulang oleh PM/User.

## Definition of Done / Checklist

- [ ] Kolom `holdings.custom_annual_growth_rate` ada, migrasi idempotent, data lama tidak rusak
- [ ] Modul engine (`get_default_growth_rate`, `calculate_projected_value`, `set_custom_growth_rate`,
      `get_holding_projection`, `get_portfolio_net_worth_projection`) berfungsi & diuji
- [ ] Default rate benar: PROPERTY +5%, VEHICLE -12%, COMMODITY +6%, kategori lain TIDAK diproyeksikan
      (current_value apa adanya)
- [ ] UI `/portfolio`: modal "Proyeksi Nilai" per holding fisik, tabel 1/5/10/20 tahun, input override
      rate, DAN disclaimer eksplisit tampil
- [ ] UI `/advisor`: info "Proyeksi Net Worth (10 Tahun)" tampil berdampingan dengan Net Worth Bersih
      (W-V19), dengan disclaimer
- [ ] Liabilities TIDAK diproyeksikan (konstan di perhitungan Net Worth proyeksi)
- [ ] `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py`,
      dan logic EQUITY/CRYPTO/FOREX/DEPOSIT — **tidak berubah**
- [ ] `git status` bersih di branch kerja
- [ ] `pytest tests/ -v` — FULL SUITE, semua pass (kecuali kegagalan jaringan sandbox yang sudah
      terdokumentasi di W-V17/W-V18/W-V19, itu boleh diabaikan kalau memang sama persis)
- [ ] Response ditulis di `docs/tasks/responses/2026-08-25-wv20-future-value-projection-response.md`,
      menyertakan raw output `git log --oneline`, `git status`, `git diff --stat`, Track A diff kosong,
      `pytest -v` (full suite), screenshot before/after termasuk disclaimer yang tampil
- [ ] Response **TIDAK BOLEH** menulis "APPROVED" — status harus `MENUNGGU VERIFIKASI PM`, siap
      diverifikasi secara independen oleh PM
