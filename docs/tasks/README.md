# PM Task Channel — Protokol Komunikasi Claude (PM) ↔ Team IDEA (Antigravity)

Folder ini adalah kanal komunikasi asinkron antara PM (Claude, dijalankan oleh Billy) dan Team IDEA
(dikerjakan lewat Google Antigravity IDE) — menggantikan proses kirim-PDF-manual. Karena keduanya bekerja
di repo yang sama, task dan laporan progress cukup berupa file di sini, ter-track oleh git seperti kode.

## Struktur folder

```
docs/tasks/
  README.md              <- file ini
  STATUS.md               <- ringkasan 1 halaman: task aktif saat ini + statusnya
  pm/                      <- task/instruksi dari PM (Claude) untuk Team IDEA
    YYYY-MM-DD-slug.md
  responses/               <- laporan penyelesaian dari Team IDEA untuk PM
    YYYY-MM-DD-slug-response.md
```

## Alur kerja

1. **PM menulis task baru** di `docs/tasks/pm/YYYY-MM-DD-slug.md`, lalu memperbarui `STATUS.md` supaya jelas
   task mana yang sedang aktif/ditunggu.
2. **Team IDEA mengerjakan** task tersebut di Antigravity. Sebelum mulai kerja apapun di sesi baru,
   cek `docs/tasks/STATUS.md` dulu untuk tahu task aktif dan statusnya (BLOCKED/TODO/IN_PROGRESS).
3. **Team IDEA melapor** dengan menulis file baru di `docs/tasks/responses/YYYY-MM-DD-slug-response.md`
   mengikuti format di `responses/README.md` — WAJIB menyertakan output mentah command (git log, git diff,
   pytest, dll), bukan hanya ringkasan naratif. Ini penting karena laporan naratif tanpa bukti mentah sudah
   beberapa kali tidak cocok dengan kondisi sebenarnya saat diverifikasi ulang.
4. **PM membaca response**, memverifikasi ulang secara independen terhadap kondisi repo yang sebenarnya
   (bukan hanya percaya isi laporan), lalu menulis task berikutnya atau menandai BLOCKED dengan alasannya.

## Status yang dipakai (di STATUS.md dan header tiap file task)

- `TODO` — task ditulis, belum dikerjakan
- `IN_PROGRESS` — sedang dikerjakan Team IDEA
- `NEEDS_VERIFICATION` — Team IDEA melapor selesai, menunggu verifikasi independen PM
- `BLOCKED` — ditemukan masalah yang harus diperbaiki sebelum lanjut; lihat file task untuk detail item yang wajib dipenuhi
- `APPROVED` — diverifikasi independen oleh PM, boleh lanjut ke task berikutnya

## Aturan penting untuk Team IDEA

- Jangan tandai task selesai di `STATUS.md` sendiri — status `APPROVED` hanya boleh ditulis PM setelah
  verifikasi independen.
- Setiap laporan response WAJIB menyertakan output command mentah (bukan ringkasan/tabel buatan sendiri)
  untuk hal-hal yang bisa diverifikasi objektif: `git log --oneline`, `git status`, `git diff --stat`,
  hasil `pytest -v` lengkap, dan `git branch -a` bila mengklaim ada branch terpisah.
- Satu commit = satu topik (lihat riwayat `docs/tasks/pm/` untuk konteks kenapa aturan ini ada).
