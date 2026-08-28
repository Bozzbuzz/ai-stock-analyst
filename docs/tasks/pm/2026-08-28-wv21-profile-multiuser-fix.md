# Task: W-V21 (TINGGI) — Perbaiki Halaman Profile: Tidak Terhubung ke Sistem Multi-User

Tanggal dibuka: 2026-08-28
Prioritas: TINGGI (bug data-integrity, pola sama dengan bug Watchlist yang sudah pernah ditemukan)
Dibuka oleh: PM (ditemukan lewat audit fungsional sistematis per fitur, bukan laporan User)

## Konteks: Kenapa Task Ini Ada

PM melakukan audit fungsional menyeluruh terhadap seluruh fitur aplikasi (bukan menunggu laporan bug
dari User). Saat menguji `/api/profile`, ditemukan bug nyata yang persis sekelas dengan bug Watchlist
yang sudah ditemukan & diperbaiki PM pada 2026-08-23 (lihat Riwayat Singkat `STATUS.md` tanggal
tersebut): fitur Profile **tidak pernah benar-benar diintegrasikan ke sistem otentikasi multi-user**
yang sudah dibangun sejak awal project (`modules/auth.py`, tabel `users`, `session['user_id']`).

## Bug yang Ditemukan (dengan Bukti Reproduksi)

Di `web_app.py` baris ~1973-2015:

```python
USER_PROFILE_DATA = {
    "display_name": "Alpha User",
    "email": "alpha.analyst@intell.institutional",
    "role": "Institutional Elite",
    ...
}

@app.route('/api/profile', methods=['GET'])
def get_profile():
    return jsonify(USER_PROFILE_DATA)

@app.route('/api/profile/update', methods=['POST'])
def update_profile():
    ...  # langsung mutasi USER_PROFILE_DATA in-place
```

Masalah konkret:

1. **`USER_PROFILE_DATA` adalah satu dict Python level-modul (in-memory), dibagi ke SELURUH user** —
   bukan dibaca dari tabel `users` berdasarkan `session['user_id']` seperti fitur lain (Portfolio,
   Watchlist, Liabilities, dll).
2. **Endpoint `/api/profile` dan `/api/profile/update` TIDAK PUNYA `@login_required` sama sekali** —
   bisa diakses dan DIUBAH oleh siapa pun tanpa login sama sekali.
3. **Dibuktikan lewat reproduksi nyata** (PM jalankan `curl` tanpa cookie/session apa pun):
   ```
   curl http://localhost:5000/api/profile
   → {"display_name": "Alpha User", "email": "alpha.analyst@intell.institutional", ...}

   curl -X POST http://localhost:5000/api/profile/update \
        -d '{"display_name": "HACKED BY ANONYMOUS"}'
   → {"success": true, ...}

   curl http://localhost:5000/api/profile   # request kedua, tanpa login lagi
   → {"display_name": "HACKED BY ANONYMOUS", ...}   # BERUBAH untuk SEMUA ORANG
   ```
4. **Dikontraskan dengan endpoint otentikasi asli yang benar** (`/api/auth/me`, sudah dilindungi
   `@login_required` dan baca dari `session['user_id']`) — untuk user uji PM yang sungguhan login
   (`pm-audit-test@example.com`, `full_name: "PM Audit Tester"`, `role: "free"`), `/api/auth/me`
   mengembalikan data yang BENAR, sementara `/api/profile` di request YANG SAMA tetap mengembalikan
   `"Alpha User" / "alpha.analyst@intell.institutional" / "Institutional Elite"` — data fiktif yang
   sama sekali tidak berhubungan dengan user yang sedang login.
5. Field `preferences` (`email_notifications`, `push_notifications`, `two_factor_auth`) dan
   `subscription`/`badges`/`ai_customization` di dalamnya PM konfirmasi murni kosmetik — tidak dipakai
   di logic manapun di codebase (bukan gerbang fitur nyata), jadi risiko fungsional langsung terbatas
   pada halaman Profile itu sendiri, TAPI tetap bug data-integrity/keamanan nyata yang harus
   diperbaiki: user tidak bisa melihat/mengubah profil mereka sendiri yang sesungguhnya, dan siapa pun
   bisa iseng mengubah tampilan Profile untuk SEMUA user sekaligus tanpa login.

## Scope Pekerjaan

1. **Hapus `USER_PROFILE_DATA` global** dan ganti dengan pembacaan/penulisan data per-user
   sesungguhnya:
   - `display_name` → kolom `full_name` di tabel `users` (`modules/auth.py`, sudah ada).
   - `email` → kolom `email` di tabel `users` (sudah ada). Perhatikan: `/api/profile/update` TIDAK
     BOLEH mengizinkan user mengganti `email` ke email yang sudah dipakai user lain — validasi
     uniqueness, ikuti pola yang sudah ada di `register_user()`.
   - `role` → kolom `role` di tabel `users` (sudah ada, contoh nilai: `free`). Field
     `role`/`badges`/`subscription` yang sifatnya "Institutional Elite"/"Premium Plan $299/mo" di versi
     lama TAMPAKNYA murni placeholder demo — silakan diskusikan dengan PM dulu kalau ternyata memang
     ada rencana produk soal tier berbayar; kalau tidak ada rencana konkret, field-field ini boleh
     disederhanakan jadi representasi apa adanya dari `role` yang sesungguhnya tersimpan di database
     (mis. `free`), BUKAN dihias jadi "Institutional Elite"/"Premium Plan" palsu.
   - `preferences` (`email_notifications`, `push_notifications`, `two_factor_auth`) dan
     `ai_customization` (`aggression`, `preferred_markets`): buat kolom baru di tabel `users` (migrasi
     non-destruktif `ALTER TABLE ADD COLUMN`, pola persis W-V18/W-V19/W-V20 — idempotent, dibungkus
     `try/except sqlite3.OperationalError: pass` di init DB), simpan sebagai JSON text kalau perlu
     struktur nested, atau kolom terpisah kalau lebih sederhana. Preferensi ini boleh tetap murni
     kosmetik/tidak mengunci fitur apa pun (sesuai temuan PM), TAPI HARUS per-user & persisten di
     database, bukan in-memory global.
2. **Tambahkan `@login_required` di `/api/profile` dan `/api/profile/update`** — ambil `user_id` dari
   `session['user_id']`, ikuti pola persis endpoint lain yang sudah benar (mis. `/api/portfolio/v10/*`).
3. **`/api/profile/update` HARUS scoped ke user yang sedang login saja** — update HANYA baris user itu
   di tabel `users` (dan/atau tabel preferensi baru), tidak pernah menyentuh data user lain.
4. Cek `templates/profile.html` — pastikan tidak ada elemen UI lain yang diam-diam masih mengandalkan
   field fiktif (`badges`, `subscription` dengan harga) yang sekarang tidak lagi realistis; sesuaikan
   tampilan seperlunya supaya konsisten dengan data asli, TANPA mendesain ulang total halaman ini (di
   luar scope task ini).
5. **Migrasi data user yang sudah ada**: karena `USER_PROFILE_DATA` sebelumnya tidak pernah benar-benar
   terhubung ke user manapun, TIDAK ADA data user asli yang perlu "diselamatkan" dari sana — cukup
   pastikan setelah fix, user yang sudah terdaftar (`full_name`/`email`/`role` mereka di tabel `users`)
   langsung tampil benar di `/profile` tanpa migrasi data tambahan.

## Batasan Keras (Non-Negotiable)

- **Track A tetap kosong**: `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`,
  `modules/market_regime.py` — TIDAK BOLEH berubah.
- **Skema database non-destruktif**: kolom baru (kalau ada) via `ALTER TABLE ADD COLUMN` idempotent,
  ikuti pola persis W-V18/19/20. Data `users` yang sudah ada TIDAK BOLEH tersentuh/hilang.
- **Wajib test IDOR/otentikasi**: tambahkan test yang membuktikan (a) request tanpa login ke
  `/api/profile` dan `/api/profile/update` ditolak (401/redirect, BUKAN 200), dan (b) dua user berbeda
  yang login masing-masing melihat & mengubah profil MEREKA SENDIRI saja, tidak saling memengaruhi
  (mirip pola test IDOR dua-user di `tests/test_wv19_liabilities.py`/`tests/test_wv20_future_value_projection.py`).
- **Tidak mengubah data live** saat testing — pakai database terisolasi/fixtures, TIDAK PERNAH
  langsung ke `data/users.db` produksi tanpa migrasi yang sudah diverifikasi test dulu.

## Definition of Done / Checklist

- [ ] `USER_PROFILE_DATA` global dihapus total dari `web_app.py`
- [ ] `/api/profile` & `/api/profile/update` dilindungi `@login_required`, baca/tulis data per-user
      sungguhan dari tabel `users` (+ kolom preferensi baru kalau diperlukan)
- [ ] Request tanpa login ke kedua endpoint ini ditolak (dibuktikan test)
- [ ] Dua user berbeda tidak saling memengaruhi data profil (dibuktikan test IDOR dua-user)
- [ ] Validasi uniqueness email saat update (tidak bisa pakai email yang sudah dipakai user lain)
- [ ] `templates/profile.html` tidak lagi menampilkan data fiktif yang menyesatkan (badges/subscription
      palsu) — konsisten dengan data asli
- [ ] `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py`
      — tidak berubah
- [ ] `git status` bersih di branch kerja
- [ ] `pytest tests/ -v` — FULL SUITE, semua pass (kecuali kegagalan jaringan sandbox yang sudah
      terdokumentasi, itu boleh diabaikan kalau memang sama persis)
- [ ] Response ditulis di `docs/tasks/responses/2026-08-28-wv21-profile-multiuser-fix-response.md`,
      menyertakan raw output `git log --oneline`, `git status`, `git diff --stat`, Track A diff kosong,
      `pytest -v` (full suite), dan bukti reproduksi bug SEBELUM fix + bukti sudah benar SESUDAH fix
      (mis. curl/Playwright dua user berbeda)
- [ ] Response **TIDAK BOLEH** menulis "APPROVED" — status harus `MENUNGGU VERIFIKASI PM`, siap
      diverifikasi secara independen oleh PM
