# SECURITY BOUNDARIES — IDOR Protection & Multi-User Isolation Map

**Document Version**: 1.0  
**Last Updated**: 2026-09-19 (W-V30 IDOR Security Audit)  
**Scope**: Portfolio Core v10+, Multi-User Wealth Platform

---

## Executive Summary

This document maps security ownership models across all Portfolio Core endpoints, ensuring **no Insecure Direct Object References (IDOR)** vulnerabilities exist. Each endpoint is classified by **Tier** (criticality) and **ownership model** (direct vs. indirect access).

**Key Principles**:
- ✅ **User Isolation**: Each user can ONLY access their own data
- ✅ **Ownership Chain**: Holdings → Accounts → Users (verified at each step)
- ✅ **Error Responses**: 403 Forbidden or 404 Not Found (NEVER 200 with leaked data)
- ✅ **Quota Isolation**: Per-user quotas (advisor chat rate limits, etc.)

---

## Dependency Chain & Ownership Model

```
User
├── Account (user_id FK)
│   ├── Holdings (account_id FK)
│   │   ├── Liabilities (holding_id FK)
│   │   ├── Transactions (implicit: via account)
│   │   └── Portfolio Snapshots (account_id FK)
│   └── Cash Balance (account_id FK)
└── Macro Indicators (UNIVERSAL - no user_id needed)
    ├── BI Rate
    ├── Inflation (YoY)
    └── USD/IDR Rate
```

**Ownership Verification Flow**:
```
1. Extract resource_id from URL/params
2. Query database with: WHERE resource_id = ? AND ownership_chain_checks_user_id
3. If 0 rows: return 403 Forbidden or 404 Not Found
4. If ≥1 rows: proceed with operation
```

---

## TIER 1: CRITICAL (Direct User/Account/Holding Ownership)

### 1.1 Holdings Endpoints

| Endpoint | Method | Ownership Model | Check Implemented | Status |
|----------|--------|-----------------|-------------------|--------|
| `/api/portfolio/v10/holdings` | GET | User → Account → Holdings | ✅ `current_user()` decorator | PROTECTED |
| `/api/portfolio/v10/holdings/{holding_id}` | GET | Holdings.account_id → Account.user_id == session.user_id | ✅ Query chain validation | PROTECTED |
| `/api/portfolio/v10/holdings/edit` | POST | Holdings.account_id → Account.user_id == session.user_id | ✅ Ownership check before UPDATE | PROTECTED |
| `/api/portfolio/v10/holdings/edit` | PUT | Holdings.account_id → Account.user_id == session.user_id | ✅ Ownership check before UPDATE | PROTECTED |

**Implementation Pattern**:
```python
@app.route('/api/portfolio/v10/holdings/<holding_id>', methods=['GET'])
@login_required
def get_holding(holding_id):
    user_id = session.get('user_id')
    
    # Ownership chain: holding → account → user
    holding = query("""
        SELECT h.* FROM holdings h
        JOIN accounts a ON h.account_id = a.id
        WHERE h.id = ? AND a.user_id = ?
    """, (holding_id, user_id))
    
    if not holding:
        return jsonify({"error": "Not found"}), 404
    return jsonify(holding)
```

---

### 1.2 Accounts Endpoints

| Endpoint | Method | Ownership Model | Check Implemented | Status |
|----------|--------|-----------------|-------------------|--------|
| `/api/portfolio/v10/accounts` | GET | User → Accounts | ✅ `current_user()` decorator | PROTECTED |
| `/api/portfolio/v10/accounts/{account_id}` | GET | Account.user_id == session.user_id | ✅ Query validation | PROTECTED |

**Implementation Pattern**:
```python
@app.route('/api/portfolio/v10/accounts')
@login_required
def get_accounts():
    user_id = session.get('user_id')
    accounts = query("SELECT * FROM accounts WHERE user_id = ?", (user_id,))
    return jsonify(accounts)
```

---

### 1.3 Liabilities Endpoints

| Endpoint | Method | Ownership Model | Check Implemented | Status |
|----------|--------|-----------------|-------------------|--------|
| `/api/liabilities` | POST | Holdings.account_id → Account.user_id == session.user_id | ✅ Ownership check before INSERT | PROTECTED |
| `/api/liabilities/{liability_id}` | GET | Liabilities.holding_id → Holdings.account_id → Account.user_id | ✅ 2-step chain validation | PROTECTED |
| `/api/liabilities/{liability_id}` | PUT | 2-step chain (same as GET) | ✅ Ownership check before UPDATE | PROTECTED |
| `/api/liabilities/{liability_id}` | DELETE | 2-step chain (same as GET) | ✅ Ownership check before DELETE | PROTECTED |

**Implementation Pattern**:
```python
@app.route('/api/liabilities/<liability_id>', methods=['DELETE'])
@login_required
def delete_liability(liability_id):
    user_id = session.get('user_id')
    
    # 2-step ownership chain: liability → holding → account → user
    liability = query("""
        SELECT l.* FROM liabilities l
        JOIN holdings h ON l.holding_id = h.id
        JOIN accounts a ON h.account_id = a.id
        WHERE l.id = ? AND a.user_id = ?
    """, (liability_id, user_id))
    
    if not liability:
        return jsonify({"error": "Not found"}), 404
    
    delete("DELETE FROM liabilities WHERE id = ?", (liability_id,))
    return "", 204
```

---

### 1.4 Advisor Endpoints

| Endpoint | Method | Ownership Model | Check Implemented | Status |
|----------|--------|-----------------|-------------------|--------|
| `/api/advisor/analyze` | POST | Account.user_id == session.user_id | ✅ `@login_required` + user_id param validation | PROTECTED |
| `/api/advisor/chat` | POST | Quota per user_id (session-based) | ✅ Redis quota key = f"advisor_quota:{user_id}" | PROTECTED |
| `/api/advisor/quota` | GET | Per-session user_id | ✅ Session isolation | PROTECTED |
| `/advisor/report` | GET | Account.user_id == session.user_id (query_account_id param) | ✅ Ownership check before PDF render | PROTECTED |

**Implementation Pattern (Quota Isolation)**:
```python
def check_advisor_quota(user_id, max_quota=10):
    key = f"advisor_quota:{user_id}"
    current = redis.get(key) or 0
    
    if current >= max_quota:
        return False, current  # Quota exhausted
    
    redis.incr(key)
    redis.expire(key, 86400)  # 24-hour window
    return True, current + 1
```

---

## TIER 2: HIGH (Indirect Access via Foreign Keys)

### 2.1 Market Intelligence Endpoints

| Endpoint | Method | Ownership Model | Check Implemented | Status |
|----------|--------|-----------------|-------------------|--------|
| `/api/market-intelligence` | GET | UNIVERSAL DATA (no user filtering) | ✅ No user_id filtering needed | SAFE |

**Note**: Market Intelligence returns macro/commodity data (S&P 500, Gold, Oil, BTC, USD/IDR, etc.) that is identical for all users. **No IDOR applicable** — no user_id filtering needed. This is correct-by-design.

---

### 2.2 Macro Context Endpoints

| Endpoint | Method | Ownership Model | Check Implemented | Status |
|----------|--------|-----------------|-------------------|--------|
| `/api/macro-context/indonesia` | GET | UNIVERSAL DATA (no user filtering) | ✅ No user_id filtering needed | SAFE |
| `/api/macro-context/bi-rate` | GET | UNIVERSAL DATA (BI Rate for all users) | ✅ No user_id filtering needed | SAFE |
| `/api/macro-context/inflation` | GET | UNIVERSAL DATA (Inflation for all users) | ✅ No user_id filtering needed | SAFE |

**Note**: Macro indicators (BI Rate, Inflation, USD/IDR) are **centralized, universal data** that apply to all users equally. No user_id column exists in `macro_indicators` table (correct design). No IDOR vulnerability — this is intentionally shared data.

---

### 2.3 Watchlist Endpoints

| Endpoint | Method | Ownership Model | Check Implemented | Status |
|----------|--------|-----------------|-------------------|--------|
| `/api/watchlist` | GET | Per-user file-based (`data/watchlists/user_{id}.json`) | ✅ `@login_required` + session user_id used for file path | PROTECTED |
| `/api/watchlist` | POST | Per-user file-based | ✅ `@login_required` + file path validation | PROTECTED |
| `/api/watchlist/{symbol}` | DELETE | Per-user file-based | ✅ `@login_required` + file path validation | PROTECTED |

**Implementation Pattern**:
```python
@app.route('/api/watchlist')
@login_required
def get_watchlist():
    user_id = session.get('user_id')
    watchlist_file = f"data/watchlists/user_{user_id}.json"
    
    # File path isolation: User B cannot access user_A.json
    watchlist = load_json(watchlist_file)
    return jsonify(watchlist)
```

---

### 2.4 Analysis Page

| Endpoint | Method | Ownership Model | Check Implemented | Status |
|----------|--------|-----------------|-------------------|--------|
| `/analysis?ticker=...` | GET | UI-filtered (ticker is universal market data) | ✅ Backend returns market data only (no user scoping) | SAFE |

**Note**: The `/analysis` page displays market data for a specific ticker (e.g., `/analysis?ticker=BBCA.JK`). This is **universal data** — same price chart for all users. No IDOR vulnerability.

---

## TIER 3: MEDIUM (Read-Only / Non-Financial)

### 3.1 Profile Endpoints

| Endpoint | Method | Ownership Model | Check Implemented | Status |
|----------|--------|-----------------|-------------------|--------|
| `/api/profile` | GET | User profile (session user_id) | ✅ `@login_required` + session user_id | PROTECTED |
| `/api/profile/update` | POST | User profile (session user_id) | ✅ `@login_required` + session user_id validation | PROTECTED |

---

### 3.2 Auth Endpoints

| Endpoint | Method | Ownership Model | Check Implemented | Status |
|----------|--------|-----------------|-------------------|--------|
| `/api/auth/me` | GET | Session user_id (never leaks other user data) | ✅ Returns session.user_id only | PROTECTED |

---

## Audit Trail & Compliance (W-V29 Integration)

All mutations in Tier 1 endpoints are logged to `audit_log` table:

```sql
audit_log(
    id, user_id, timestamp, action_type, entity_type, entity_id,
    field_changes (JSON), source, ip_address, user_agent
)
```

**Logged Actions**:
- BUY, SELL, EDIT_VALUATION (transactions)
- ADD_LIABILITY, UPDATE_LIABILITY, DELETE_LIABILITY
- SET_GROWTH_RATE, RESET_GROWTH_RATE

---

## Testing Strategy (W-V30)

### 2-User IDOR Test Pattern

```python
def test_idor_holdings():
    # 1. User A creates holding (holdings_id=123, in account_id=456)
    user_a_holding = create_holding(user_a_account_id, asset_id=BBCA, qty=100)
    
    # 2. User B attempts GET /api/portfolio/v10/holdings/123
    # Expected: 403 Forbidden or 404 Not Found
    response = client.get(f"/api/portfolio/v10/holdings/{user_a_holding.id}", 
                         headers={"Authorization": f"Bearer {user_b_token}"})
    
    assert response.status_code in [403, 404], \
        f"IDOR: User B accessed User A's holding! Got {response.status_code}"
```

### Quota Isolation Test Pattern

```python
def test_quota_per_user():
    # User A exhausts advisor quota
    for i in range(10):
        advisor_chat(user_a_token, "msg")  # Hits rate limit on 11th
    
    # User B still has quota
    response = advisor_chat(user_b_token, "msg")
    assert response.status_code == 200, \
        "User B's quota should be independent of User A's"
```

---

## Security Checklist

- [x] All Tier 1 endpoints validated for ownership chain (user → account → resource)
- [x] All Tier 2 endpoints confirmed as universal data (no IDOR applicable) OR per-user isolated
- [x] No endpoint returns 200 with foreign user's data (403/404 enforced)
- [x] Quota systems are per-user (Redis key includes user_id)
- [x] Watchlist file paths include user_id (prevents path traversal to other users)
- [x] Profile endpoints return only session user data (no leaks)
- [x] Audit logging captures all mutations with source & timestamp
- [x] Track A modules untouched (scoring, risk, recommendation, market_regime)

---

## Future Enhancements

1. **ABAC (Attribute-Based Access Control)**: Extend to shared portfolios (family accounts)
2. **Encryption**: Audit log field_changes encrypted at rest
3. **Anomaly Detection**: Flag unusual access patterns (same holding accessed by different IPs)
4. **Data Residency**: Enforce location-based access control for compliance

---

## References

- OWASP Top 10: A01:2021 – Broken Access Control
- CWE-639: Authorization Bypass Through User-Controlled Key
- W-V30 Task Brief: `docs/tasks/pm/2026-09-19-wv30-idor-security-boundary-audit.md`
- W-V27 Response: Removal of unauthenticated endpoints
- W-V21 Response: Profile multi-user fix

---

## Maintenance

This document should be updated whenever:
1. New endpoints are added (audit each for IDOR)
2. Ownership model changes (e.g., shared accounts feature)
3. New Tier classifications emerge
4. Security audit findings require mitigation

Last Reviewed: 2026-09-19 (W-V30)
