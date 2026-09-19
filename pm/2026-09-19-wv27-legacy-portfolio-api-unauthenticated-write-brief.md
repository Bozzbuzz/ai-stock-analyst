# Brief Task: W-V27 — Legacy Portfolio API: 8 Unauthenticated Endpoints (KRITIS)

**Task ID**: W-V27  
**Priority**: KRITIS (Critical Security Issue)  
**Complexity**: SEDANG (Medium)  
**Estimated Effort**: 4-6 hours  
**Deadline**: ASAP (after W-V28/29/30 PM verification)  

---

## Executive Summary

**The Problem**:
During systematic security audit on 2026-08-29, discovered 8 legacy portfolio endpoints accessible without login, including 5 POST endpoints that **can write/modify portfolio data without authentication**. This is a critical authorization bypass vulnerability.

**The Impact**:
- Anyone on the internet can READ entire portfolio (all_assets, stocks, crypto, bonds, etc.)
- Anyone can WRITE/MODIFY portfolio (add assets, remove assets, update cash balance)
- Data stored in single global `data/portfolio.json` file (not per-user isolation)
- No rate limiting, no IP restrictions
- Endpoint: `POST /api/portfolio/add-asset` can inject arbitrary asset data to shared portfolio

**Example Attack Vector**:
```bash
curl -X POST http://target/api/portfolio/add-asset \
  -H "Content-Type: application/json" \
  -d '{"asset_id": "MALWARE", "quantity": 999999, "price": 0.01}'
```
No authentication needed. Portfolio is modified for ALL users.

**Solution Scope**:
Remove these 8 endpoints entirely. They are:
1. **Legacy Portfolio Manager** (`modules/portfolio_manager.py`) — entire module deprecated
2. **Global Portfolio File** (`data/portfolio.json`) — no longer used in multi-user Portfolio Core v10
3. **8 Routes in `web_app.py`** — routes mapped to legacy manager

Frontend has already moved to Portfolio Core v10 (W-V10 through W-V20 completed). No active template references the legacy endpoints.

---

## Vulnerable Endpoints (MUST REMOVE)

| Endpoint | Method | Auth | Impact | Status |
|----------|--------|------|--------|--------|
| `/api/portfolio/stats` | GET | ❌ NONE | Read all portfolio data | GLOBAL data leak |
| `/api/portfolio/chart` | GET | ❌ NONE | Read portfolio trends | GLOBAL data leak |
| `/api/portfolio/ai-summary` | GET | ❌ NONE | Read AI summary | GLOBAL data leak |
| `/api/portfolio/update-cash` | POST | ❌ NONE | **Modify cash balance** | **WRITE** 🔴 |
| `/api/portfolio/add-asset` | POST | ❌ NONE | **Add asset to portfolio** | **WRITE** 🔴 |
| `/api/portfolio/remove-asset` | POST | ❌ NONE | **Remove asset** | **WRITE** 🔴 |
| `/api/portfolio/add-equity` | POST | ❌ NONE | **Add equity** | **WRITE** 🔴 |
| `/api/portfolio/remove-equity` | POST | ❌ NONE | **Remove equity** | **WRITE** 🔴 |

**All 8 endpoints are DEPRECATED and NOT referenced by any active template or route.**

---

## Audit Evidence

**Verification Method**: Grep search of entire codebase + direct curl test
```bash
# Search for references to legacy endpoints in templates
$ grep -r "/api/portfolio/stats\|/api/portfolio/chart\|/api/portfolio/add-asset" templates/
# Result: NO MATCHES (no active template uses these endpoints)

# Direct API test without authentication
$ curl http://localhost:5000/api/portfolio/stats
# Result: 200 OK + full portfolio data (PROVES VULNERABILITY)
```

**Codebase Impact**:
- `modules/portfolio_manager.py` — ONLY used by these 8 routes, nowhere else
- `data/portfolio.json` — GLOBAL shared file, not part of Portfolio Core v10
- `web_app.py` — 8 route handlers that ONLY call legacy manager

**No breaking changes**: Portfolio Core v10 (accounts/holdings/transactions/etc.) is completely independent. Removing legacy routes will NOT affect any active functionality.

---

## Implementation Options

### **Option A: TOTAL REMOVAL** ✅ RECOMMENDED
**Approach**: Clean deletion of all legacy code
1. Delete all 8 route handlers from `web_app.py`
2. Delete `modules/portfolio_manager.py` entire module
3. Delete `data/portfolio.json` file
4. Delete template `templates/index.html` if it only served these endpoints (verify first)
5. Verify NO import statements reference `portfolio_manager.py` anywhere

**Pros**:
- ✅ Complete elimination of attack surface
- ✅ Cleaner codebase (no dead code)
- ✅ No need for ongoing auth patches

**Cons**:
- Slightly more aggressive (but justified for deprecated code)

**Verification**:
```bash
# After deletion, verify NO references remain
$ grep -r "portfolio_manager\|/api/portfolio/stats" . --include="*.py" --include="*.html"
# Should return: NO MATCHES
```

### **Option B: ADD AUTHENTICATION** (NOT RECOMMENDED)
Add `@login_required` to 8 routes, scoped to user's portfolio. More work, incomplete fix since:
- Still need to convert global `data/portfolio.json` to per-user
- Code is deprecated (better to remove than maintain)

---

## Step-by-Step Execution

### **Phase 1: Code Inspection** (15 min)
1. Open `web_app.py` and locate all 8 route handlers:
   ```python
   @app.route('/api/portfolio/stats', ...)
   @app.route('/api/portfolio/chart', ...)
   # ... etc
   ```
2. Verify each handler calls only `modules.portfolio_manager` functions
3. Search for `import portfolio_manager` in `web_app.py` (1 import statement expected)
4. Open `modules/portfolio_manager.py` and confirm it's only ~200 lines (deprecated manager)

### **Phase 2: Deletion** (10 min)
**In `web_app.py`:**
1. Delete import: `from modules import portfolio_manager` (or similar)
2. Delete all 8 route handlers (@app.route decorators + function bodies)
   - Search for function names: `portfolio_stats()`, `portfolio_chart()`, etc.

**In filesystem:**
1. Delete file: `modules/portfolio_manager.py`
2. Delete file: `data/portfolio.json`
3. **Check only**: Don't delete `templates/index.html` yet — check if it's referenced elsewhere first
   - If ONLY serves legacy endpoints → delete it
   - If serves other routes → leave it (will be unused but harmless)

### **Phase 3: Verification** (15 min)
1. **Grep verification**:
   ```bash
   grep -r "portfolio_manager" . --include="*.py" --include="*.html" --include="*.js"
   # Should return: ZERO matches
   
   grep -r "/api/portfolio/stats\|/api/portfolio/chart\|/api/portfolio/add-asset" . --include="*.py" --include="*.html" --include="*.js"
   # Should return: ZERO matches
   ```

2. **Syntax check**:
   ```bash
   python -m py_compile web_app.py
   # Should pass without error
   ```

3. **Test suite**:
   ```bash
   pytest tests/ -v
   # All tests should pass (no test references legacy endpoints)
   ```

4. **Track A check**:
   ```bash
   git diff HEAD~1 HEAD -- modules/scoring.py modules/risk.py modules/recommendation.py modules/market_regime.py
   # Should show: ZERO lines changed
   ```

### **Phase 4: Git Commit**
1. Stage changes:
   ```bash
   git add -A
   ```
2. Commit message:
   ```
   fix(portfolio): remove unauthenticated legacy portfolio api endpoints (W-V27)
   
   - Delete 8 unauthenticated routes from web_app.py
   - Remove modules/portfolio_manager.py (deprecated, no active references)
   - Remove data/portfolio.json (global shared file, superseded by Portfolio Core v10)
   - Verify zero references remain in codebase via grep
   - Track A modules untouched (git diff confirmed)
   ```

---

## Success Criteria

✅ **All 8 endpoints removed and verified deleted**
- `grep -r "portfolio_manager"` returns 0 matches
- `grep -r "/api/portfolio/stats"` returns 0 matches

✅ **No breaking changes to active functionality**
- Portfolio Core v10 (`/api/portfolio/v10/*`) continues working
- `/portfolio` page continues working (uses v10 endpoints)
- `/advisor` continues working

✅ **All tests pass**
- `pytest tests/ -v` shows all tests passing (or same failures as before, unrelated)
- No new regressions

✅ **Track A protected**
- `git diff` shows 0 lines changed in scoring/risk/recommendation/market_regime

✅ **Git clean**
- `git status` shows no uncommitted changes
- Commits pushed to remote

---

## Testing Approach

### Unit Tests
**No unit tests to write** — this is deletion of deprecated code, not new functionality. Existing tests already don't reference these endpoints (verified via grep).

### Integration Test (Optional but Recommended)
After deletion, manually verify:
1. Server starts without errors
2. New Portfolio v10 endpoints still work: `GET /api/portfolio/v10/holdings` (requires login)
3. Attempting old endpoint returns 404: `GET /api/portfolio/stats` (no longer exists)

**Example verification script**:
```bash
# Start server
python web_app.py &

# Test new endpoint (should work)
curl -H "Authorization: Bearer $TOKEN" http://localhost:5000/api/portfolio/v10/holdings
# Expected: 200 OK (with holdings data)

# Test old endpoint (should fail)
curl http://localhost:5000/api/portfolio/stats
# Expected: 404 Not Found
```

---

## Common Pitfalls to Avoid

❌ **Don't forget to remove the import**
- Deleting route handlers but leaving `from modules import portfolio_manager` will cause import error

❌ **Don't accidentally delete Portfolio Core v10**
- `modules/portfolio_core/` is DIFFERENT from legacy `modules/portfolio_manager.py`
- Only delete `portfolio_manager.py`, keep `portfolio_core/`

❌ **Don't assume templates are gone**
- Use grep to VERIFY no template references the endpoints
- Don't just assume `templates/index.html` is unused

❌ **Don't skip Track A verification**
- Always run `git diff` to confirm scoring/risk/recommendation/market_regime untouched

---

## References & Related Tasks

**Previous Security Audit Tasks**:
- W-V24 (Aug 2026): Removed unauthenticated `/api/ai-assistant` endpoint
- W-V21 (Aug 2026): Fixed multi-user isolation in `/api/profile` endpoints

**Portfolio Core v10 Reference**:
- W-V10: Portfolio Core Foundation
- W-V10.5: Transaction & P&L Engine
- W-V11: Multi-Account & Data Import
- W-V12-20: Portfolio features & Net Worth Intelligence (all use v10 endpoints, not legacy)

**Security Standard**:
- All portfolio endpoints MUST have `@login_required` decorator
- All data MUST be scoped to `session['user_id']`
- IDOR checks MUST verify user owns resource (documented in W-V30: SECURITY_BOUNDARIES.md)

---

## Questions for Team IDEA?

Before starting, clarify:
1. **Template deletion**: Should `templates/index.html` be deleted, or kept for archival?
   - Recommend: Check if it's referenced anywhere → if not, delete for cleanliness
2. **Data cleanup**: Should `data/portfolio.json` be backed up before deletion?
   - Recommend: Not needed (this file is never used by any active code; it's a legacy artifact)

---

## Checklist for Completion

- [ ] Inspect `web_app.py` for 8 route handlers
- [ ] Inspect `modules/portfolio_manager.py` (verify it's only ~200 lines, deprecated code)
- [ ] Delete import statement from `web_app.py`
- [ ] Delete all 8 route handlers from `web_app.py`
- [ ] Delete `modules/portfolio_manager.py` file
- [ ] Delete `data/portfolio.json` file
- [ ] Verify `templates/index.html` status (delete if unused, note if kept)
- [ ] Run grep verification (0 matches for portfolio_manager, /api/portfolio/stats, etc.)
- [ ] Run syntax check: `python -m py_compile web_app.py`
- [ ] Run full test suite: `pytest tests/ -v`
- [ ] Verify Track A untouched: `git diff -- modules/scoring.py modules/risk.py modules/recommendation.py modules/market_regime.py`
- [ ] Create commit with message
- [ ] Push to remote
- [ ] Response document with raw git output

---

## Attribution & Audit Trail

**Discovered by**: PM systematic security audit, 2026-08-29  
**Risk Level**: KRITIS (authorization bypass, write access without auth)  
**Test Evidence**: Curl test without auth returned 200 + portfolio data  
**Impact Scope**: 8 endpoints, 2 files (portfolio_manager.py, data/portfolio.json)  
**Frontend Impact**: ZERO (no active template uses these endpoints)  
**Portfolio Core v10 Impact**: ZERO (completely independent codebase)

---

**Status**: Ready for Team IDEA  
**Assigned**: Immediate (after W-V28/29/30 PM verification)  
**Contact PM if**: Any ambiguity on which files to delete or what "active references" means
