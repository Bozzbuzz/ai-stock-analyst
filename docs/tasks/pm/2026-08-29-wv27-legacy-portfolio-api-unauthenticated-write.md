# Task: W-V27 (KRITIS) — 8 Endpoint Legacy Portfolio API Tanpa Autentikasi, Termasuk 5 Endpoint yang Bisa MENULIS Data (Write Tanpa Login)

Tanggal dibuka: 2026-08-29
Prioritas: KRITIS (write access tanpa autentikasi ke file server)
Dibuka oleh: PM (ditemukan lewat audit fungsional mendalam Task #15 — Watchlist & Analysis page,
diperluas jadi audit konsistensi otentikasi di seluruh `web_app.py` setelah menemukan pola serupa
W-V24)

## Konteks: Kenapa Task Ini Ada

Setelah menemukan endpoint legacy tanpa auth di W-V24 (`/api/ai-assistant`), PM melakukan pengecekan
sistematis ke SEMUA route Flask di `web_app.py` untuk mencari pola serupa (route tanpa
`@login_required` langsung di bawah `@app.route`). Ditemukan **8 endpoint legacy portfolio** yang
semuanya tanpa autentikasi — dan yang lebih parah dari W-V24: **5 di antaranya adalah endpoint
`POST` yang bisa MENULIS/MENGUBAH data**, bukan cuma membaca.

## Bug: Modul `modules/portfolio_manager.py` — "LEGACY PORTFOLIO MANAGER (DEPRECATED)" Masih Hidup Penuh, Tanpa Auth Sama Sekali

Docstring file itu sendiri sudah mengaku:
```python
"""
LEGACY PORTFOLIO MANAGER (DEPRECATED)
Replaced by Wealth Platform W-V10 (modules/portfolio_core/* and modules/transactions/*).
Retained for backwards compatibility until full platform deprecation cycle.
"""
```
Modul ini menyimpan **SATU portofolio GLOBAL bersama** (bukan per-user!) di file
`data/portfolio.json`, dibaca/ditulis lewat `get_portfolio()`/`save_portfolio()` tanpa `user_id`
sama sekali — persis pola bug yang sama seperti `USER_PROFILE_DATA` global dict yang PM temukan &
perbaiki di W-V21 (Profile), tapi kali ini untuk data PORTOFOLIO, dan endpoint-nya TIDAK PERNAH
diberi `@login_required`:

| Endpoint | Method | Fungsi | Bisa Menulis? |
|---|---|---|---|
| `/api/portfolio/stats` | GET | `calculate_portfolio_stats()` | Tidak |
| `/api/portfolio/chart` | GET | `get_historical_equity_curve()` | Tidak |
| `/api/portfolio/ai-summary` | GET | `generate_ai_portfolio_summary()` | Tidak |
| `/api/portfolio/update-cash` | **POST** | Ubah `rdn_balance`/`forex_usd_value` | **YA** |
| `/api/portfolio/add-asset` | **POST** | Tambah aset baru (stocks/crypto/dll) | **YA** |
| `/api/portfolio/remove-asset` | **POST** | Hapus aset dari portofolio | **YA** |
| `/api/portfolio/add-equity` | **POST** | Alias lama untuk add-asset | **YA** |
| `/api/portfolio/remove-equity` | **POST** | Alias lama untuk remove-asset | **YA** |

**TIDAK SATU PUN** dari 8 route ini punya `@login_required` — dikonfirmasi lewat pembacaan langsung
tiap definisi fungsi di `web_app.py` (~baris 1120-1343).

**Reproduksi PM** (server live, TANPA session cookie / TANPA login sama sekali):
```bash
curl -s -i -X GET http://localhost:5000/api/portfolio/stats
# → HTTP/1.1 200 OK — mengembalikan SELURUH isi portofolio (all_assets, stocks, crypto, bonds,
#   rdn_balance, total_value_idr, dst) tanpa perlu login sama sekali.
```
PM TIDAK menjalankan endpoint `POST` mutasinya secara langsung (untuk menghindari mengubah state
server tanpa perlu), tapi kode `api_portfolio_update_cash()`/`api_portfolio_add_asset()`/
`api_portfolio_remove_asset()` di `web_app.py` (~baris 1149-1343) dikonfirmasi TIDAK ADA pengecekan
sesi/login apa pun sebelum memanggil `save_portfolio()` — secara struktur kode, endpoint-endpoint ini
PASTI bisa dipanggil dan menulis ke `data/portfolio.json` oleh siapa saja tanpa autentikasi.

**Dikonfirmasi TIDAK dipakai UI aktif manapun**: `grep -rn` ke seluruh `templates/` untuk kedelapan
path endpoint ini menghasilkan NIHIL — tidak ada satu pun template yang masih memanggilnya. Sama
seperti kasus `/api/ai-assistant` di W-V24, ini backend legacy yang frontend-nya sudah tidak ada,
TAPI Flask tetap melayani route-nya ke siapa pun yang tahu URL-nya langsung.

### Dampak Nyata

1. **Write tanpa autentikasi**: siapa pun di internet bisa memanggil `add-asset`/`remove-asset`/
   `update-cash` untuk mengubah isi `data/portfolio.json` di server — bisa dipakai untuk merusak
   /mengotori data (garbage injection), atau (tergantung bagaimana modul ini dipakai di tempat lain)
   berpotensi menampilkan data yang salah kalau ada bagian sistem lain yang masih membaca file
   legacy ini.
2. **Data terbukti sudah "hidup"**: PM konfirmasi lewat `curl` bahwa `data/portfolio.json` di
   environment ini SUDAH BERISI data yang berbeda dari `DEFAULT_PORTFOLIO` di kode (ada ticker
   "DEWA" dan "FIRE" yang tidak ada di default) — membuktikan file ini memang aktif ditulisi di
   suatu titik, entah lewat endpoint ini atau proses lain, dan terus tersimpan di server tanpa
   proteksi apa pun untuk mencegah penulisan lanjutan oleh pihak tak berwenang.
3. Sama seperti W-V24, kalaupun dampaknya "cuma" ke satu file portofolio demo/legacy yang terpisah
   dari sistem multi-user asli (SQLite `data/users.db` via `modules/portfolio_core/*`), TETAP ada
   celah write-access tanpa otentikasi yang aktif di server produksi — prinsip keamanan dasar
   (defense in depth) tetap harus diperbaiki, terlepas dari seberapa "penting" data yang
   terpengaruh.

## Batasan Keras (Non-Negotiable)

- **`modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py`
  adalah Track A** — TIDAK BOLEH berubah sama sekali. Task ini HANYA menyentuh `web_app.py` (dan
  opsional `modules/portfolio_manager.py`/`data/portfolio.json` kalau dipilih opsi hapus total).
- **Jangan ubah logika `/api/portfolio/v10/*`** (sistem Portfolio Core W-V10 yang aktif dan sudah
  benar, per-user, terverifikasi berulang kali) — task ini murni soal 8 endpoint LEGACY non-v10 di
  atas.
- **Tidak mengubah data live** saat testing — pakai database/file terisolasi seperti biasa.

## Fix yang Diharapkan (pilih salah satu, sama seperti pola W-V24)

**Opsi A (direkomendasikan, karena sudah dikonfirmasi tidak dipakai UI manapun)**: Hapus total
kedelapan endpoint ini beserta `modules/portfolio_manager.py` dan `data/portfolio.json` (setelah
Team IDEA verifikasi ulang sendiri tidak ada dependency lain yang masih memanggil modul ini —
`grep -rn "portfolio_manager\|get_portfolio()\|save_portfolio(" .` untuk memastikan).

**Opsi B (kalau ternyata ada bagian lain yang PM lewatkan masih butuh modul ini)**: Tambahkan
`@login_required` di KEDELAPAN endpoint, DAN — karena `get_portfolio()`/`save_portfolio()` tidak
scoped per-user — evaluasi ulang apakah modul ini perlu dimigrasikan agar per-user (mirip pola
migrasi W-V21 untuk Profile), atau cukup dikunci jadi read-only untuk admin/testing internal saja
(didiskusikan dulu dengan PM sebelum implementasi, karena ini keputusan produk/arsitektur, bukan
cuma tambal auth).

## Definition of Done / Checklist

- [ ] Kedelapan endpoint (`stats`, `chart`, `ai-summary`, `update-cash`, `add-asset`, `remove-asset`,
      `add-equity`, `remove-equity`) TIDAK LAGI bisa diakses/ditulis tanpa autentikasi (baik lewat
      penghapusan total / Opsi A, ATAU lewat penambahan `@login_required` + evaluasi scoping data /
      Opsi B) — sertakan alasan pilihan di response
- [ ] Kalau Opsi A (hapus): buktikan lewat `grep -rn "portfolio_manager\|/api/portfolio/stats\|/api/portfolio/chart\|/api/portfolio/ai-summary\|/api/portfolio/update-cash\|/api/portfolio/add-asset\|/api/portfolio/remove-asset\|/api/portfolio/add-equity\|/api/portfolio/remove-equity" .` bahwa tidak ada referensi tersisa di kode maupun template
- [ ] Kalau Opsi B (proteksi): test baru yang membuktikan request tanpa login ke KEDELAPAN endpoint
      ditolak 401
- [ ] Sistem Portfolio Core aktif (`/portfolio`, `/api/portfolio/v10/*`) TIDAK TERPENGARUH sama
      sekali — tetap berfungsi normal sesudah perubahan
- [ ] `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py`
      — tidak berubah
- [ ] `git status` bersih di branch kerja
- [ ] `pytest tests/ -v` — FULL SUITE, semua pass (kecuali kegagalan jaringan sandbox yang sudah
      terdokumentasi, itu boleh diabaikan kalau memang sama persis)
- [ ] Response ditulis di
      `docs/tasks/responses/2026-08-29-wv27-legacy-portfolio-api-unauthenticated-write-response.md`,
      menyertakan raw output `git log --oneline`, `git status`, `git diff --stat`, Track A diff kosong,
      `pytest -v` (full suite), dan bukti sebelum fix (curl tanpa login berhasil) vs sesudah fix
      (curl tanpa login ditolak, ATAU endpoint sudah tidak ada/404) untuk minimal 2-3 endpoint
      representatif (satu GET, satu POST mutasi)
- [ ] Response **TIDAK BOLEH** menulis "APPROVED" — status harus `MENUNGGU VERIFIKASI PM`, siap
      diverifikasi secara independen oleh PM
