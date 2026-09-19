# Task: W-V29 (SEDANG) — Transaction Audit Log: Immutable History & Change Tracking

Tanggal dibuka: 2026-09-19
Prioritas: SEDANG (compliance & debugging — track portfolio mutations)
Dibuka oleh: PM (follow-up dari W-V27 security fixes & portfolio data integrity)

## Konteks: Kenapa Task Ini Ada

Setelah W-V27 menutup celah write-access tanpa autentikasi ke `data/portfolio.json`, sistem sudah aman dari pihak eksternal. Namun, sistem masih kekurangan **audit trail internal**: tidak ada log lengkap siapa mengubah apa, kapan, dan dari mana (web UI vs API endpoint vs back-office script). Ini penting untuk:

1. **Debugging**: kalau user melaporkan data "hilang" atau "berubah aneh", PM bisa trace siapa & kapan perubahan terjadi
2. **Compliance**: audit trail immutable untuk kebutuhan regulatory/pengawasan (terutama penting kalau user pakai aplikasi untuk KUH pencatatan aset pribadi)
3. **Fraud Detection**: monitor pola perubahan mencurigakan (mis. buy/sell dalam hitungan detik berulang kali, akun yang tiba-tiba punya holding besar)
4. **User Accountability**: menunjukkan user riwayat aksi mereka sendiri ("kapan saya terakhir edit holding ini?")

## Bug/Gap yang Diaddress

Tidak ada "bug" per se, tapi **functional gap**: semua modifikasi portfolio (BUY, SELL, edit valuation, add/update/delete liability, set custom growth rate) disimpan langsung ke `data/users.db` tanpa rekam jejak **who/when/how** — hanya database state yang tersimpan, bukan history.

## Fix yang Diharapkan

### **Bagian A: Schema & Audit Log Engine**

1. **Tabel `audit_log`** baru di `data/users.db`:
   ```sql
   CREATE TABLE audit_log (
       id INTEGER PRIMARY KEY AUTOINCREMENT,
       user_id INTEGER NOT NULL,
       timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
       action_type TEXT NOT NULL,  -- BUY, SELL, EDIT_VALUATION, ADD_LIABILITY, DELETE_LIABILITY, SET_GROWTH_RATE, etc.
       entity_type TEXT NOT NULL,  -- holding, liability, account, portfolio_settings
       entity_id INTEGER,          -- holding_id, liability_id, account_id, or NULL for portfolio-level
       field_changes JSON,         -- {"quantity": {"old": 100, "new": 120}, "price": {"old": 5000, "new": 5100}}
       source TEXT NOT NULL,       -- API endpoint path atau UI component (e.g., "/api/portfolio/v10/transactions/add", "UI:portfolio-edit-modal")
       ip_address TEXT,            -- Client IP (dari REMOTE_ADDR)
       user_agent TEXT,            -- Browser/client info (dari User-Agent header)
       FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
   )
   ```

2. **Helper `log_audit_event(user_id, action_type, entity_type, entity_id, field_changes, source, request=None)`** di `modules/portfolio_core/audit_log.py`:
   - Catat field-level changes (old/new values) untuk debugging akurat
   - Ekstrak IP & User-Agent dari Flask `request` jika provided
   - Timestamp automatic (CURRENT_TIMESTAMP SQL)
   - Idempotent schema migration (check table exists sebelum CREATE)

### **Bagian B: Integration ke Transaction Engine**

Setiap transaction mutation harus trigger `log_audit_event()`:

1. **`record_transaction()` di `modules/transactions/models.py`**:
   - Setelah sukses INSERT/UPDATE, call `log_audit_event(user_id, action_type="BUY"/"SELL"/"...", entity_type="holding", entity_id=holding_id, ...)`
   - Catat quantity/price lama vs baru

2. **`edit_holding_position()` di `modules/portfolio_core/holdings_engine.py`**:
   - Log setiap field yang berubah (quantity, current_price, last_valued_at, valuation_notes, custom_annual_growth_rate)

3. **Liability CRUD** di `modules/portfolio_core/liability_engine.py`:
   - `add_liability()` → log action_type="ADD_LIABILITY"
   - `update_liability()` → log action_type="UPDATE_LIABILITY" dengan field changes
   - `delete_liability()` → log action_type="DELETE_LIABILITY"

4. **`set_custom_growth_rate()` & `reset_growth_rate()`** di `modules/portfolio_core/future_value_engine.py`:
   - Log growth rate changes

### **Bagian C: Query Endpoints (Optional Bonus, Recommended)**

Jika time permit, implementasikan `GET /api/audit-log` endpoint:
```python
@app.route('/api/audit-log')
@login_required
def api_get_audit_log():
    """Return user's own audit log (10 recent entries default, paginated)"""
    user_id = session.get('user_id')
    limit = int(request.args.get('limit', 10))
    offset = int(request.args.get('offset', 0))
    
    # Fetch dari audit_log WHERE user_id = session.user_id ORDER BY timestamp DESC LIMIT limit OFFSET offset
    # Return sebagai JSON dengan human-readable action names & entity descriptions
```

Gunakan di `/profile` page untuk menampilkan activity timeline user ("Last 10 Changes to Your Portfolio").

## Track A Protection

- `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py` tidak boleh diubah.
- Perubahan: `modules/portfolio_core/audit_log.py` (baru), `modules/transactions/models.py`, `modules/portfolio_core/holdings_engine.py`, `modules/portfolio_core/liability_engine.py`, `modules/portfolio_core/future_value_engine.py`, `database/db.py` (schema migration), dan web_app.py (optional `/api/audit-log` endpoint).

## Definition of Done / Checklist

- [ ] `audit_log` table diciptakan via idempotent migration di `init_portfolio_db()`
- [ ] `modules/portfolio_core/audit_log.py` menyediakan `log_audit_event()` helper yang robust
- [ ] Integration ke semua transaction/valuation/liability mutators:
  - [ ] `record_transaction()` logs BUY/SELL actions dengan quantity/price old→new
  - [ ] `edit_holding_position()` logs valuation edits dengan field changes
  - [ ] Liability CRUD (add/update/delete) all logged
  - [ ] Growth rate changes logged
- [ ] IP & User-Agent tracking (ekstrak dari `request` Flask)
- [ ] Response format include human-readable action names ("Beli 100 lembar BBCA @ Rp 8,500", "Ubah valuasi properti Rp 100M → Rp 120M")
- [ ] Optional: `/api/audit-log` endpoint dengan pagination (limit/offset)
- [ ] Test baru memverifikasi:
  - [ ] Log entry diciptakan untuk setiap transaction type (BUY, SELL, etc.)
  - [ ] Field changes (old/new) ter-capture dengan akurat
  - [ ] API audit-log returns 10 recent entries correctly paginated
  - [ ] Idempotent migration doesn't break jika dijalankan berkali-kali
- [ ] Track A modules kosong via `git diff`
- [ ] `git status` bersih
- [ ] Response ditulis di `docs/tasks/responses/2026-09-19-wv29-transaction-audit-log-response.md`, menyertakan raw output `git log`, `git status`, `git diff --stat`, Track A diff kosong, dan sample audit log query output (10 recent entries)
- [ ] Response **TIDAK BOLEH** menulis "APPROVED" — status harus `MENUNGGU VERIFIKASI PM`
