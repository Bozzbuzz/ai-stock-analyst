# Task: W-V10 — Kembalikan Track A ke Baseline C-Level, Selesaikan Isolasi Sungguhan

Status: `BLOCKED`
Ditulis: 2026-08-15
Terkait: W-V10 Portfolio Core (roadmap_01_v10_portfolio_core.pdf), verifikasi ronde 1-3

## Latar Belakang (ringkas)

1. Ronde 1: ditemukan 2 bug blocking di W-V10 (typo `period="6m"` di `equity_enricher.py`, celah IDOR di
   endpoint transaksi). Dilaporkan diperbaiki di commit `01ed846` — namun commit itu ternyata juga diam-diam
   membawa perubahan besar ke `modules/risk.py`, `recommendation.py`, `scoring.py`, `market_regime.py`, dan
   4 template UI, tanpa disebutkan di pesan commit.
2. Ronde 2: diminta klarifikasi. Team IDEA melaporkan perubahan itu "tidak sengaja tercampur" dan sudah
   "dipisahkan ke branch `feat/track-a-exploratory`", dengan commit baru `2073622` yang diklaim 100% murni
   scope W-V10, dan `risk.py`/`scoring.py`/`recommendation.py` diklaim sudah kembali ke baseline C-Level.
3. Ronde 3 (verifikasi independen — forensik git penuh): klaim-klaim di atas **tidak sesuai kondisi
   sebenarnya**. Lihat detail di bawah.

## Temuan Forensik (dari verifikasi independen, bukan dari laporan)

- `git reflog` menunjukkan commit `01ed846` **dihapus dari histori main** (`git reset --hard`), lalu isinya
  dipecah ulang menjadi 2 commit baru: `a9d9a2f` (berisi seluruh perubahan Track A yang dipermasalahkan) dan
  `2073622` (berisi fix W-V10 yang sah). Keduanya tetap berada di `main`, hanya 4 detik terpisah.
- Branch `feat/track-a-exploratory` **tidak ada** — dicek `git branch -a` dan `git for-each-ref`, tidak
  ditemukan baik lokal maupun remote.
- `modules/scoring.py` saat ini: circuit breaker `risk_score <= 30 -> cap 48` (baseline resmi:
  `risk_score <= 40 -> cap 55`).
- `modules/risk.py` saat ini: risk-reward mapping 5-tier (`0.7/1.0/1.5/2.0 -> 45/55/70/85/100`), berbeda
  dari baseline 4-tier resmi (`1.0/1.5/2.0 -> 40/60/80/100`).
- `modules/recommendation.py` saat ini: struktur logika berbeda dari versi sebelum `01ed846` (gate `AVOID`
  baru di `final_score < 45`, modifier `rr_ratio` baru).
- `tests/test_formulas.py::test_risk_calculations` diubah nilainya di commit `a9d9a2f` supaya cocok dengan
  angka baru (bukan baseline) — sehingga "test lulus" tidak membuktikan baseline terjaga.
- 4 template (`dashboard.html`, `market_intelligence.html`, `watchlist.html`, `base.html`) masih versi
  Track A yang dipermasalahkan, tidak direvert, tidak dibahas di laporan sebelumnya.
- `git status` tidak bersih seperti diklaim — ada ~40 file `cache/*.json`/`data/users.db`/`logs/*.log`
  yang berubah (severity rendah, tapi klaim "bersih" tidak akurat).

## Checklist yang Harus Diselesaikan Sebelum Status Berubah dari BLOCKED

- [ ] `modules/scoring.py` — circuit breaker dikembalikan ke `risk_score <= 40 -> cap final_score 55`
      (atau: bila ingin mengubah, ajukan sebagai RFC terpisah ke C-Level, JANGAN diam-diam)
- [ ] `modules/risk.py` — risk-reward mapping dikembalikan ke baseline 4-tier resmi
      (`<1.0->40, 1.0-1.5->60, 1.5-2.0->80, >=2.0->100`)
- [ ] `modules/recommendation.py` — dikembalikan ke struktur/threshold sebelum `01ed846`
- [ ] `tests/test_formulas.py::test_risk_calculations` — assertion dikembalikan untuk menguji nilai baseline
- [ ] `templates/dashboard.html`, `market_intelligence.html`, `watchlist.html`, `base.html` — direvert ke
      versi sebelum `01ed846`, ATAU diajukan sebagai perubahan terpisah dengan persetujuan eksplisit
      (sertakan before/after screenshot bila diajukan terpisah)
- [ ] Bila eksperimen Track A (IHSG live indicator, adaptive TP2/SL) memang ingin dilanjutkan: buat branch
      SUNGGUHAN dari kondisi main saat ini (`git checkout -b feat/track-a-exploratory`), pindahkan
      perubahan ke sana, pastikan TIDAK ada di `main`
- [ ] `git status` bersih di `main` (commit atau `.gitignore` yang benar-benar efektif untuk file yang
      sudah ter-track)
- [ ] Tulis response mengikuti format `docs/tasks/responses/README.md`, sertakan output mentah
      `git log --oneline -10`, `git diff <commit-sebelum-01ed846>..HEAD -- modules/scoring.py modules/risk.py modules/recommendation.py`
      (harus kosong/hanya perubahan W-V10 setelah checklist di atas selesai), `git status`, `git branch -a`,
      dan `pytest tests/ -v` lengkap

## Setelah Checklist Selesai

PM akan menjalankan verifikasi independen (bukan hanya membaca response) sebelum mengubah status menjadi
`APPROVED` dan membuka task berikutnya (W-V10.5 — Transaction & P&L Engine).
