# Instruksi untuk Agent/AI yang Bekerja di Repo Ini

Ini berlaku untuk SIAPA PUN (manusia atau AI agent — Antigravity, Claude Code, atau lainnya) yang
membuka repo ini untuk mengerjakan task.

## 1. WAJIB sinkron dulu, di awal SETIAP sesi

```
git fetch origin main
git status
```

Kalau branch lokal Anda ketinggalan dari `origin/main`, jalankan `git pull origin main` (atau
merge/rebase sesuai konvensi branch Anda) SEBELUM membaca task apa pun atau mulai coding.

Kenapa ini wajib, bukan sekadar saran: project ini sudah beberapa kali mengalami masalah nyata
karena sesi kerja dimulai dari checkout yang basi — task yang sudah `APPROVED` dikerjakan ulang,
task baru dari PM tidak terlihat, atau hasil kerja dua sesi saling menimpa. Detail insiden ada di
`docs/tasks/STATUS.md` bagian "Riwayat Singkat".

## 2. Baca `docs/tasks/STATUS.md` setelah sinkron

File itu adalah satu-satunya sumber kebenaran soal task apa yang aktif, task apa yang sudah
`APPROVED`, dan urutan pengerjaan (beberapa task sengaja di-sequence, jangan dikerjakan paralel).

## 3. Sebelum submit hasil kerja: sinkron ulang, lalu push

```
git fetch origin main
git pull origin main   # atau merge, sesuai konvensi
git push origin <branch-kerja-anda>
```

Jangan biarkan hasil kerja Anda hanya ada di komputer lokal — kalau tidak di-push ke `main` (atau
branch yang di-review PM), PM tidak akan pernah melihatnya.

## 4. Batasan keras yang berlaku di SEMUA task (kecuali task itu sendiri bilang sebaliknya)

- `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py`
  ("Track A") tidak boleh diubah tanpa instruksi eksplisit dari PM di brief task tersebut.
- Response task ditulis di `docs/tasks/responses/`, HARUS menyertakan raw output (`git log`,
  `git status`, `git diff --stat`, hasil `pytest -v`) — dan TIDAK BOLEH menulis kata "APPROVED".
  Status approval hanya ditentukan lewat verifikasi independen oleh PM.
