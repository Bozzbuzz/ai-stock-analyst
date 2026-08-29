# Task: W-V24 (TINGGI) — Endpoint `/api/ai-assistant` Legacy Tanpa Autentikasi & Tanpa Rate Limit (AI API Abuse Vector)

Tanggal dibuka: 2026-08-29
Prioritas: TINGGI (celah keamanan + potensi biaya AI API tak terbatas)
Dibuka oleh: PM (ditemukan lewat audit fungsional mendalam Task #13 — AI Advisor chat & recommendation quality)

## Konteks: Kenapa Task Ini Ada

PM melanjutkan audit fungsional mendalam ke fitur AI Advisor (`/advisor`, sistem W11.5) setelah
menyelesaikan W-V21/22/23. Sistem AI Advisor yang AKTIF dan benar (`modules/agents/base_agent.py`,
`modules/agents/portfolio_advisor_agent.py`, endpoint `/api/advisor/chat`) sudah diverifikasi BENAR:
punya `@login_required`, IDOR check via `_validate_advisor_account_id()`, DAN rate limit 10
query/user/jam via `check_and_record_rate_limit()`.

**Namun**, ditemukan endpoint LAMA/LEGACY yang MASIH HIDUP di `web_app.py` dan TIDAK PERNAH
dibersihkan setelah redesign W-V17 (AI Advisor redesign, lihat
`docs/tasks/pm/2026-08-23-wv17-ai-advisor-redesign.md`):

## Bug: `POST /api/ai-assistant` — Tanpa Login, Tanpa Rate Limit, Meneruskan ke Gemini/Claude API

`web_app.py` baris ~2135:
```python
@app.route('/api/ai-assistant', methods=['POST'])
def ai_assistant():
    ...
```

Catatan kritis:
- **TIDAK ADA `@login_required`** di atas route ini — siapa pun di internet bisa memanggilnya
  tanpa login sama sekali.
- **TIDAK ADA rate limiting apa pun** (tidak seperti `/api/advisor/chat` yang pakai
  `check_and_record_rate_limit`, max 10 query/user/jam).
- Endpoint ini menerima `message`, `page_type`, `ticker`, `history`, `model` (`gemini`/`claude`)
  langsung dari body request TANPA VALIDASI, lalu meneruskannya ke Gemini API (`genai.GenerativeModel`)
  ATAU Claude API (`requests.post("https://api.anthropic.com/v1/messages", ...)`) menggunakan
  **API key milik aplikasi sendiri** (`GEMINI_API_KEY`/`CLAUDE_API_KEY` dari `.env` project).
- Template yang dulu memanggil endpoint ini (`templates/index.html`, chat widget mengambang di
  baris ~4157 & ~4199) **TIDAK PERNAH lagi di-render oleh route manapun** — `grep render_template`
  membuktikan tidak ada `render_template('index.html', ...)` di `web_app.py` sama sekali. Ini
  template mati peninggalan sebelum redesign W-V17 (route dashboard sekarang pakai
  `dashboard.html`, `/advisor` pakai `advisor_dashboard.html`).
- **TAPI endpoint backend-nya TETAP HIDUP dan bisa dipanggil langsung** — frontend yang mati tidak
  berarti API-nya ikut mati. Flask tetap melayani route ini ke siapa saja yang tahu/menebak URL-nya.

**Reproduksi PM** (server live, TANPA session cookie / TANPA login sama sekali):
```bash
curl -s -i -X POST http://localhost:5000/api/ai-assistant \
  -H "Content-Type: application/json" \
  -d '{"page_type":"dashboard","message":"halo test tanpa login"}'
# → HTTP/1.1 200 OK (endpoint MEMPROSES REQUEST SEPENUHNYA tanpa cek auth apa pun)
```
5x request beruntun ke endpoint yang sama juga semuanya `200 OK` — tidak ada throttle sama sekali.

### Dampak Nyata

Di sandbox PM, `GEMINI_API_KEY`/`CLAUDE_API_KEY` tidak dikonfigurasi sehingga responsnya cuma
pesan "belum dikonfigurasi" — TAPI di **production**, kalau kedua env var itu terisi (yang memang
tujuannya supaya AI Advisor asli berfungsi), endpoint ini akan:
1. Meneruskan request SIAPA SAJA (anonim, tanpa akun) ke Gemini/Claude API sungguhan, memakai kuota
   & biaya billing API key milik aplikasi/pemilik project.
2. Tidak ada batas jumlah request — bisa dipanggil ribuan kali per detik oleh siapa pun/bot, dengan
   potensi tagihan API yang membengkak tak terkendali (cost-abuse / potential DoS terhadap kuota API).
3. Bisa disalahgunakan sebagai "proxy AI API gratis anonim" oleh pihak luar yang menemukan endpoint
   ini (tidak butuh akun aplikasi sama sekali).
4. `message`/`history` yang sepenuhnya dikontrol pemanggil anonim diteruskan mentah-mentah ke dalam
   system prompt/LLM — potensi prompt injection untuk mengeksploitasi persona AI Asisten (risiko
   sekunder, dampak utama tetap di poin 1-3 di atas).

## Batasan Keras (Non-Negotiable)

- **`modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py`
  adalah Track A** — TIDAK BOLEH berubah sama sekali. Task ini HANYA menyentuh `web_app.py` (dan
  opsional `templates/index.html` kalau dipilih opsi hapus total).
- **Jangan ubah logika `/api/advisor/*`** (sistem AI Advisor W11.5 yang sudah benar dan terverifikasi)
  — task ini murni soal endpoint LEGACY `/api/ai-assistant`.
- **Tidak mengubah data live** saat testing — pakai database terisolasi/fixtures seperti biasa.

## Fix yang Diharapkan (pilih salah satu, didiskusikan dulu kalau ragu)

**Opsi A (direkomendasikan kalau endpoint ini benar-benar sudah tidak dipakai UI manapun)**:
Hapus total endpoint `/api/ai-assistant` beserta fungsi `ai_assistant()` di `web_app.py`, dan hapus
`templates/index.html` beserta kode JS chat widget yang memanggilnya (baris ~4152-4210-an) kalau
template itu terbukti benar-benar tidak direferensikan route manapun. **Sebelum menghapus, Team IDEA
WAJIB verifikasi ulang sendiri** (bukan cuma percaya laporan PM) bahwa tidak ada route/redirect lain
yang mem-render `index.html`, dan tidak ada halaman aktif lain yang memuat script yang memanggil
`/api/ai-assistant`.

**Opsi B (kalau ternyata endpoint ini masih dipakai/diperlukan di suatu tempat yang PM lewatkan)**:
Tambahkan `@login_required` di atas route, tambahkan rate limiting yang setara dengan
`/api/advisor/chat` (pakai `check_and_record_rate_limit`/`get_user_rate_limit_info` yang sudah ada
di `modules/agents/base_agent.py`, jangan bikin sistem rate-limit baru yang terpisah), dan validasi
input (`message`, `page_type`, `ticker`) dengan wajar (panjang maksimum, tipe data).

## Definition of Done / Checklist

- [ ] Endpoint `/api/ai-assistant` TIDAK LAGI bisa dipanggil tanpa autentikasi DAN tanpa rate limit
      (baik lewat penghapusan total / Opsi A, ATAU lewat penambahan proteksi setara `/api/advisor/chat`
      / Opsi B) — sertakan alasan kenapa opsi yang dipilih
- [ ] Kalau Opsi A (hapus): buktikan lewat `grep -rn "api/ai-assistant\|index.html" .` bahwa tidak ada
      referensi tersisa di kode maupun template
- [ ] Kalau Opsi B (proteksi): test baru yang membuktikan request tanpa login ditolak 401, dan request
      ke-11 dalam 1 jam oleh user yang sama ditolak (rate limited) — pola sama seperti test IDOR/rate
      limit pada task-task sebelumnya
- [ ] Sistem AI Advisor aktif (`/advisor`, `/api/advisor/*`) TIDAK TERPENGARUH sama sekali — tetap
      berfungsi normal sesudah perubahan
- [ ] `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py`
      — tidak berubah
- [ ] `git status` bersih di branch kerja
- [ ] `pytest tests/ -v` — FULL SUITE, semua pass (kecuali kegagalan jaringan sandbox yang sudah
      terdokumentasi, itu boleh diabaikan kalau memang sama persis)
- [ ] Response ditulis di
      `docs/tasks/responses/2026-08-29-wv24-unauthenticated-ai-assistant-endpoint-response.md`,
      menyertakan raw output `git log --oneline`, `git status`, `git diff --stat`, Track A diff kosong,
      `pytest -v` (full suite), dan bukti sebelum fix (curl tanpa login berhasil 200) vs sesudah fix
      (curl tanpa login ditolak, ATAU endpoint sudah tidak ada/404)
- [ ] Response **TIDAK BOLEH** menulis "APPROVED" — status harus `MENUNGGU VERIFIKASI PM`, siap
      diverifikasi secara independen oleh PM
