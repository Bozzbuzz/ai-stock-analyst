# Task: W-V14 (P1) — AI Advisor: Konektivitas Penuh ke Portfolio

Tanggal dibuka: 2026-08-19
Prioritas: TINGGI
Dibuka oleh: PM (via investigasi kode `/advisor` + `templates/advisor_dashboard.html`, `modules/advisor/*`, `web_app.py`)

## Latar Belakang

Investigasi PM terhadap `/advisor` (`templates/advisor_dashboard.html`, `modules/advisor/portfolio_analyzer.py`,
`modules/agents/portfolio_advisor_agent.py`, route di `web_app.py` baris 2079-2128) menemukan:

- Data dasar **sudah** live dari Portfolio W-V10 (`get_user_accounts`, `get_account_holdings`) dan bug session
  `user_id` dari W-V13.5 sudah benar diterapkan di route `/advisor`. Ini bukan bug, ini konfirmasi baseline.
- **Tapi** AI Advisor berjalan sebagai modul terisolasi — tidak menyerap fitur-fitur Portfolio yang sudah dibangun
  di W-V13.x. Beberapa contoh konkret:
  1. **Tidak ada filter per-akun.** `analyze_user_portfolio()` menerima parameter `account_id` tapi frontend
     tidak pernah mengirimkannya — padahal W-V13.3 sudah punya multi-akun dengan nama kustom
     (`GET /api/portfolio/v10/accounts`). Advisor selalu menampilkan agregat seluruh akun, user tidak bisa
     minta saran khusus 1 broker/akun.
  2. **Concentration Risk terduplikasi.** Card "Concentration Risk (HHI)" di advisor dihitung ulang secara
     independen di `portfolio_analyzer.py`, padahal sudah ada Risk Engine W-V12 lengkap dengan VaR/Expected
     Shortfall/Alerts yang di-reuse di Portfolio via `GET /api/risk/var` dan `GET /api/risk/alerts` (W-V13.1).
     Advisor tidak menariknya sama sekali.
  3. **TWR/XIRR tidak muncul.** `GET /api/portfolio/v10/returns` (W-V13) sudah menghitung return metrics yang
     presisi, tapi Advisor tidak menyertakannya dalam analisis atau konteks chat.
  4. **Rebalancing Simulator tidak terhubung.** Rekomendasi BUY/HOLD/SELL berdiri sendiri, tanpa tautan ke
     `GET /api/portfolio/v10/target-allocation` (drift aktual vs target, W-V13.1) yang sudah ada di Portfolio.
  5. **Dividend/Tax context tidak dipakai.** `GET /api/portfolio/v10/income-calendar` dan
     `GET /api/portfolio/v10/tax-summary` (W-V13.2) tidak pernah masuk sebagai konteks jawaban chat agent,
     padahal relevan untuk pertanyaan strategi ("kapan cash flow dari dividen?", "berapa potensi pajak saya?").
  6. **Rate-limit badge chat di-hardcode.** `advisor_dashboard.html` baris 76: teks "10 queries/hr" statis di
     HTML, tidak sinkron dengan kuota aktual yang dienforce backend (perlu dicek di `PortfolioAdvisorAgent`/
     rate-limit middleware — jika belum ada endpoint untuk expose sisa kuota, sertakan itu di scope).

## Tujuan

Jadikan `/advisor` sebagai lapisan intelijen di ATAS seluruh data Portfolio yang sudah ada — bukan modul
paralel yang punya logic sendiri-sendiri. Prinsip W-V13.1 berlaku di sini juga: **reuse, jangan duplikasi**.

## Scope Pekerjaan

1. **Account Selector** — Tambahkan dropdown/selector akun di `advisor_dashboard.html` (reuse pattern dari
   `portfolio.html`), kirim `account_id` yang dipilih ke `/api/advisor/analyze`, `/api/advisor/recommendations`,
   dan `/api/advisor/chat`. Default: semua akun (agregat, seperti sekarang) jika tidak dipilih.
2. **Reuse Risk Engine W-V12** — Ganti card "Concentration Risk (HHI)" custom dengan data dari
   `GET /api/risk/var` dan `GET /api/risk/alerts` (endpoint yang sama persis dipakai `/risk` dan Portfolio
   W-V13.1). Jangan hitung ulang HHI atau skor risiko baru di `portfolio_analyzer.py` — kalau field HHI masih
   dibutuhkan sebagai pelengkap, boleh dipertahankan sebagai metrik sekunder, tapi status risiko utama HARUS
   dari Risk Engine yang sama dengan halaman lain (single source of truth).
3. **TWR/XIRR di Stat Row** — Tambahkan 1 stat card baru menampilkan return metrics dari
   `GET /api/portfolio/v10/returns`.
4. **Rebalancing CTA** — Setiap kartu rekomendasi BUY/SELL menyertakan tombol/link yang mengarah ke simulator
   rebalancing Portfolio (`/portfolio#target-allocation-modal` atau section terkait), TIDAK membangun ulang
   simulator baru di halaman advisor.
5. **Konteks Dividend/Tax di Chat Agent** — `PortfolioAdvisorAgent.answer_user_query()` menyertakan ringkasan
   dari `income-calendar` dan `tax-summary` ke dalam `context_payload` yang dikirim ke LLM, supaya agent bisa
   menjawab pertanyaan terkait dividen/pajak secara akurat (tetap dengan disclaimer pajak seperti di W-V13.2,
   JANGAN hilangkan disclaimer itu).
6. **Rate-Limit Live** — Sinkronkan badge "N queries/hr" dengan kuota aktual dari backend (buat endpoint kecil
   jika belum ada, atau sertakan `remaining_quota` di response `/api/advisor/chat`).

## Batasan Keras (Non-Negotiable)

- **Track A tetap kosong**: `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`,
  `modules/market_regime.py` — TIDAK BOLEH berubah. Verifikasi dengan
  `git diff modules/scoring.py modules/risk.py modules/recommendation.py modules/market_regime.py` harus
  menghasilkan output kosong.
- **Tidak ada logic risk/scoring BARU yang duplikat** dari `modules/risk_management/*` atau
  `modules/portfolio_core/rebalancer.py` yang sudah ada — panggil endpoint yang sudah ada, jangan tulis ulang
  rumusnya.
- **Tidak mengubah data live** — semua testing pakai database terisolasi/test fixtures, TIDAK PERNAH langsung
  ke `data/users.db` produksi.
- **IDOR/session tetap aman** — filter `account_id` di endpoint HARUS tetap scoped ke `user_id` dari session
  (jangan percaya `account_id` dari client tanpa validasi kepemilikan akun tsb oleh user yang login).
- Task ini FOKUS backend/data connectivity. Perubahan visual besar-besaran BUKAN scope task ini — itu ada di
  W-V14.1 (task terpisah, dikerjakan setelah/paralel dengan koordinasi ke design team). Perubahan HTML di sini
  cukup yang minimal untuk menampilkan data baru (pakai styling existing, jangan redesign).

## Definition of Done / Checklist

- [ ] Account selector berfungsi, `account_id` diteruskan end-to-end ke 3 endpoint advisor
- [ ] Card risiko di advisor menampilkan angka IDENTIK dengan `/risk` dan Portfolio (reuse endpoint, bukan hitung ulang)
- [ ] Stat card TWR/XIRR tampil dan akurat dibanding `/api/portfolio/v10/returns`
- [ ] Rekomendasi BUY/SELL punya CTA ke Rebalancing Simulator Portfolio
- [ ] Chat agent bisa jawab pertanyaan dividen/pajak dengan data akurat + disclaimer pajak tetap ada
- [ ] Badge rate-limit chat sinkron dengan kuota backend riil
- [ ] `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py` — **tidak berubah** (buktikan dengan git diff kosong)
- [ ] Tidak ada logic scoring/risk BARU yang duplikat dari engine yang sudah ada
- [ ] Validasi kepemilikan akun (IDOR) untuk parameter `account_id` baru di semua endpoint terkait
- [ ] `git status` bersih di branch kerja; testing di database terisolasi, TIDAK PERNAH di live DB
- [ ] `pytest tests/ -v` semua pass (sertakan test baru untuk account filter, reuse risk endpoint, return metrics di advisor, IDOR check)
- [ ] Response ditulis di `docs/tasks/responses/2026-08-19-wv14-ai-advisor-portfolio-connectivity-response.md`, menyertakan raw output `git log --oneline`, `git status`, `git diff --stat`, Track A diff kosong, dan `pytest -v` (ikuti format response W-V13.x yang sudah ada)
- [ ] Response **TIDAK BOLEH** menulis "APPROVED" — siap diverifikasi secara independen oleh PM
