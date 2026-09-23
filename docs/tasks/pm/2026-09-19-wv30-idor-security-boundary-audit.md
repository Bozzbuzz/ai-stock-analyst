# Task: W-V30 (SEDANG-TINGGI) — IDOR Security: Boundary Audit & Fix

Tanggal dibuka: 2026-09-19
Prioritas: SEDANG-TINGGI (security audit — systematically close user isolation gaps)
Dibuka oleh: PM (follow-up dari W-V27 security fixes)

## Konteks: Kenapa Task Ini Ada

Setelah W-V27 menutup legacy portfolio endpoints, sistem sudah lebih aman. Namun, **IDOR (Insecure Direct Object References)** adalah vektor serangan yang terus relevan — ketika aplikasi mengambil `user_id`/`holding_id`/`liability_id` dari request (URL param, query string, JSON body) tanpa memverifikasi bahwa **current user yang login punya akses** ke object itu.

Audit PM terhadap endpoints menunjukkan:
- ✅ **SUDAH PROTECTED**: `/api/advisor/*`, `/api/risk/*`, `/api/portfolio/v10/*`, `/api/profile/*`, liabilities endpoints
- ⚠️ **BELUM AUDIT LENGKAP**: `/api/market-intelligence/*`, watchlist endpoints, analysis page, macro context endpoints

Task ini fokus pada **systematic boundary testing** untuk memastikan TIDAK ADA endpoint finansial yang bisa di-bypass akses control-nya.

## Bug/Gap yang Diaddress

**Functional Gap** (bukan bug aktif yang diketahui, tapi potential):
1. `/api/market-intelligence/*` endpoints — tidak ada `user_id` parameter, tapi perlu dikonfirmasi tidak ada hidden IDOR via query params
2. `/api/watchlist/*` endpoints — setelah W-V21 fix, sudah punya `@login_required`, tapi perlu diverifikasi query filtering per-user
3. `/api/macro-context/*` endpoints (W-V15) — endpoint makro universal (same data untuk semua user), jadi tidak applicable IDOR, tapi perlu dikonfirmasi logic-nya
4. Analysis page (`/analysis?ticker=...`) — tidak ada user_id filtering visible, confirm apakah hanya UI filtering atau ada backend validation

## Fix yang Diharapkan

### **Bagian A: IDOR Boundary Audit Protocol**

Untuk SETIAP endpoint `POST/PUT/DELETE` atau `GET` yang **menerima user-scoped data**, Team IDEA harus:

1. **Identify**:
   - Endpoint path & method
   - User-identifying parameters (explicit `user_id`, implicit via `session['user_id']`, atau via ownership chain — e.g., `holding_id` → must own holding)
   - What data/operation is affected

2. **Test** (implementasikan automated test suite):
   - User A membuat resource (e.g., holding, liability, custom growth rate)
   - User B mencoba akses User A's resource dengan:
     - Mengirim `user_id` A di parameter (`/api/liabilities?user_id=1` kalau dia user 2)
     - Mengirim `holding_id` A (kalau endpoint support holding_id param)
     - Lainnya sesuai endpoint design
   - **Expected**: 403 Forbidden atau 404 Not Found (BUKAN 200 OK dengan data User A)

3. **Fix** (kalau test gagal):
   - Tambahkan ownership check: `_check_user_owns_holding(holding_id, session['user_id'])` atau sejenis
   - Trigger exception (403) jika check gagal
   - Catat dependency: holding → account → user chain

### **Bagian B: Endpoints to Audit**

**Tier 1 (CRITICAL — Direct User/Account/Holding Ownership)**:
- [ ] `GET /api/portfolio/v10/holdings` + filter params (`account_id`, `asset_class`)
- [ ] `POST/PUT /api/portfolio/v10/holdings/edit` (holding mutations)
- [ ] `GET /api/portfolio/v10/accounts` + filter params
- [ ] `POST/DELETE /api/liabilities/*` (all liability endpoints)
- [ ] `GET /api/advisor/analyze?account_id=...` (Advisor analysis per account)
- [ ] `POST /api/advisor/chat` (quota & data isolation)

**Tier 2 (HIGH — Indirect Access via Foreign Keys)**:
- [ ] `GET /api/market-intelligence` (confirm: no user_id filtering needed, truly universal data)
- [ ] `GET /api/macro-context/indonesia` (confirm: truly universal)
- [ ] `GET/POST /api/watchlist/*` (after W-V21, should be per-user file-based)
- [ ] `GET /analysis?ticker=...` (UI filtering only? or backend isolation?)

**Tier 3 (MEDIUM — Read-Only / Non-Financial)**:
- [ ] `GET /api/profile` (already protected per W-V21, confirm still working)
- [ ] `GET /api/auth/me` (should not leak other user data)

### **Bagian C: Test Implementation**

Create `tests/test_wv30_idor_security_boundary.py`:

```python
def test_idor_holdings_get_other_user():
    """User B tries to read User A's holdings"""
    user_a = create_test_user("a@test.com")
    user_b = create_test_user("b@test.com")
    
    # User A creates account & holding
    account_a = create_account(user_a.id, "My Broker")
    holding_a = create_holding(account_a.id, "BBCA.JK", 100, 9000)
    
    # User B tries to GET /api/portfolio/v10/holdings?holding_id=<holding_a.id>
    with app.test_client() as client:
        client.post("/login", data={"email": "b@test.com", "password": "test123"})
        resp = client.get(f"/api/portfolio/v10/holdings/{holding_a.id}")
        assert resp.status_code == 403, f"IDOR vulnerability: User B accessed User A's holding (status {resp.status_code})"

def test_idor_liabilities_update_other_user():
    """User B tries to update User A's liability"""
    # Similar: User A creates liability, User B tries PUT /api/liabilities/<id>
    # Expected: 403 Forbidden
    pass

def test_idor_advisor_quota_exhaustion():
    """Verify /api/advisor/chat quota is per-user, not global"""
    # Exhaust User A's quota (10 requests), confirm User B still has 10/10
    pass
```

### **Bagian D: Documentation & Boundary Map**

Buat `docs/SECURITY_BOUNDARIES.md` yang mendokumentasikan:
- Per-endpoint ownership model
- Dependency chain (holding → account → user)
- What IDOR tests cover apa & apa yg belum

## Track A Protection

- `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py` tidak boleh diubah.
- Perubahan: `modules/portfolio_core/` helpers (tambah ownership checks jika perlu), `web_app.py` (fix IDOR gaps), test baru, docs.

## Definition of Done / Checklist

- [ ] IDOR audit completed untuk SEMUA `POST/PUT/DELETE` endpoints (Tier 1 minimum, Tier 2+ strongly recommended)
- [ ] Automated test suite mencakup:
  - [ ] 2-user IDOR attempts untuk setiap Tier 1 endpoint
  - [ ] Expected 403/404 responses (bukan 200 + data)
  - [ ] Quota isolation test (user A exhaust quota, user B unaffected)
- [ ] IDOR gaps (jika ditemukan) sudah di-fix:
  - [ ] Ownership checks added ke vulnerable endpoints
  - [ ] Test re-run dan verified 403 returned
- [ ] `docs/SECURITY_BOUNDARIES.md` documented dengan ownership model per endpoint
- [ ] Track A modules kosong via `git diff`
- [ ] `git status` bersih
- [ ] `pytest tests/test_wv30_idor_security_boundary.py -v` all pass (100%)
- [ ] Response ditulis di `docs/tasks/responses/2026-09-19-wv30-idor-security-boundary-audit-response.md`, menyertakan:
  - [ ] Raw output `git log`, `git status`, `git diff --stat`, Track A diff kosong
  - [ ] IDOR test suite output (all pass)
  - [ ] List of endpoints audited + IDOR gap status (all clear / X gaps found & fixed)
  - [ ] `docs/SECURITY_BOUNDARIES.md` summary
- [ ] Response **TIDAK BOLEH** menulis "APPROVED" — status harus `MENUNGGU VERIFIKASI PM`

## Notes

- **Priority**: IDOR-nya adalah security boundary yang KRITIS untuk multi-user system. Ini WAJIB diaudit sistematis sebelum production use.
- **Effort**: Test-heavy task; implementasi perubahan kode (jika gap ditemukan) biasanya ringkas (1-3 baris ownership check per endpoint).
- **Dependency**: Task ini BISA dimulai sekarang (independen dari W-V28/W-V29), tapi eksekusi SEBAIKNYA SETELAH W-V27/W-V28/W-V29 sudah APPROVED untuk hindari merge conflict.
