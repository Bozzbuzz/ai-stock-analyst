# W-V35: Dashboard vs Endpoint Scoring Parity
## Fix Critical Scoring Inconsistency

**Task ID**: W-V35  
**Priority**: 🔴 KRITIS (Blocking all recommendations)  
**Effort**: 1-2 weeks, 40-60 hours  
**Owner**: Team IDEA (Dev 1)  
**Blocker**: None (can start immediately)

---

## **Executive Summary**

**Problem**: Same ticker shows different scores on dashboard vs `/api/analyze` endpoint.

**Root Cause**: 
- `modules/scanner.py` calls `calculate_final_score()` with wrong parameter order
- Dashboard missing `valuation_bonus` calculation
- Result: Dashboard ranking ≠ Endpoint scoring

**Example**:
```
BBCA via Dashboard:  Score 72 (no valuation bonus)
BBCA via Endpoint:   Score 78 (with valuation bonus)
↓
User sees different recommendations!
```

**Solution**: Ensure BOTH paths use identical scoring formula with ALL components.

---

## **Detailed Scope**

### **1. Root Cause Analysis**

**Dashboard path** (`modules/scanner.py` → `calculate_final_score`):
```python
# Current (WRONG):
score = calculate_final_score(
    value_score=fundamental.value_score,
    technical_score=technical.technical_score,
    risk_score=risk.risk_score,
    market_score=market.get("market_score", 50),
    growth_score=0,  # ❌ Not passed
    sentiment_score=0,  # ❌ Not passed
    # ❌ Missing: max_score_used, data_completeness, valuation_bonus
)
```

**Endpoint path** (`web_app.py` → `analyze()`):
```python
# Current (CORRECT):
score = calculate_final_score(
    value_score=fundamental.value_score,
    technical_score=technical.technical_score,
    risk_score=risk.risk_score,
    market_score=market.get("market_score", 50),
    growth_score=growth_score,  # ✅ Passed
    sentiment_score=50.0,  # ✅ Passed
    max_score_used=fundamental.max_score,  # ✅ Passed
    data_completeness=data_completeness,  # ✅ Passed
    valuation_bonus=fair_value.valuation_bonus  # ✅ Passed
)
```

**Impact**:
- Valuation bonus can be +10% to +20%
- Growth score affects final by ~5%
- Sentiment score affects final by ~5%
- **Total difference: up to 35% in score**

---

### **2. Files to Modify**

#### **File 1: `modules/scanner.py`**

**Find**: Line with `calculate_final_score()` call in dashboard scanning logic

**Current**:
```python
score = calculate_final_score(
    value_score=fundamental.value_score,
    technical_score=technical.technical_score,
    risk_score=risk.risk_score,
    market_score=market.get("market_score", 50),
    growth_score=0,
    sentiment_score=0,
)
```

**Change to**:
```python
# Calculate growth_score (from fundamental or default)
growth_score = fundamental.growth_score if hasattr(fundamental, 'growth_score') else 0

# Get valuation bonus from fair_value module
fair_value = calculate_fair_value(fundamental_info, technical.price)
valuation_bonus = fair_value.valuation_bonus if hasattr(fair_value, 'valuation_bonus') else 0

score = calculate_final_score(
    value_score=fundamental.value_score,
    technical_score=technical.technical_score,
    risk_score=risk.risk_score,
    market_score=market.get("market_score", 50),
    growth_score=growth_score,  # ✅ Now included
    sentiment_score=50.0,  # ✅ Default sentiment
    max_score_used=fundamental.max_score,  # ✅ Now included
    data_completeness=fundamental.data_completeness,  # ✅ Now included
    valuation_bonus=valuation_bonus  # ✅ Now included
)
```

**Validation**:
- [ ] Verify `fair_value` module is imported
- [ ] Verify `fundamental.growth_score` exists
- [ ] Verify all parameters match endpoint call

---

#### **File 2: `modules/scoring.py`**

**Check**: `calculate_final_score()` function signature

**Ensure it**:
1. ✅ Accepts all 8 parameters:
   - `value_score`
   - `technical_score`
   - `risk_score`
   - `market_score`
   - `growth_score`
   - `sentiment_score`
   - `max_score_used`
   - `data_completeness`
   - `valuation_bonus`

2. ✅ Uses ALL of them in formula (not just some)

3. ✅ Weights are correct:
   ```
   final = (
       value_score × 0.35 +
       technical_score × 0.15 +
       risk_score × 0.25 +
       market_score × 0.20 +
       growth_score × 0.05 +  # ← Check this is included
       sentiment_score × 0.00 +  # ← Can be 0, but must be parsed
   )
   final += valuation_bonus  # ← Must be added
   ```

---

### **3. Testing Strategy**

#### **Test 1: Dashboard vs Endpoint Consistency** (CRITICAL)

```python
# test_wv35_scoring_parity.py

def test_dashboard_vs_endpoint_identical():
    """Verify dashboard and endpoint produce identical scores"""
    test_tickers = ['BBCA.JK', 'BBRI.JK', 'BMRI.JK', 'TLKM.JK', 'ADRO.JK', 'UNVR.JK']
    
    for ticker in test_tickers:
        # Get score from dashboard
        dashboard_score = scan_watchlist([ticker])[0]['score']
        
        # Get score from endpoint
        endpoint_response = analyze_ticker(ticker)
        endpoint_score = endpoint_response['final_score']
        
        # Must be identical
        assert abs(dashboard_score - endpoint_score) < 0.01, \
            f"{ticker}: Dashboard {dashboard_score} != Endpoint {endpoint_score}"

def test_all_parameters_included():
    """Verify all scoring components are used"""
    # Test with high growth, high sentiment, high valuation bonus
    score_1 = calculate_final_score(
        value_score=50, technical_score=50, risk_score=50, market_score=50,
        growth_score=0, sentiment_score=0,
        max_score_used=100, data_completeness=1.0, valuation_bonus=0
    )
    
    score_2 = calculate_final_score(
        value_score=50, technical_score=50, risk_score=50, market_score=50,
        growth_score=100, sentiment_score=100,
        max_score_used=100, data_completeness=1.0, valuation_bonus=20
    )
    
    # score_2 must be higher (by ~25-30 points)
    assert score_2 > score_1 + 20, \
        f"Growth/sentiment/valuation not affecting score: {score_1} vs {score_2}"

def test_valuation_bonus_impact():
    """Verify valuation_bonus is actually added"""
    score_no_bonus = calculate_final_score(..., valuation_bonus=0)
    score_with_bonus = calculate_final_score(..., valuation_bonus=15)
    
    # Must have ~15 point difference
    assert (score_with_bonus - score_no_bonus) >= 10, \
        "Valuation bonus not being added"
```

---

#### **Test 2: Spot Check Against Manual Calculation** (10+ tickers)

| Ticker | Dashboard | Endpoint | Diff | Pass? |
|--------|-----------|----------|------|-------|
| BBCA.JK | 78.5 | 78.5 | 0.0 | ✅ |
| BBRI.JK | 72.3 | 72.3 | 0.0 | ✅ |
| ... | ... | ... | ... | ... |

---

### **4. Code Review Checklist**

Before merging, verify:

- [ ] Scanner.py calls `calculate_final_score()` with ALL 8 parameters
- [ ] Parameters passed in same order as endpoint
- [ ] `fundamental.growth_score` properly extracted
- [ ] `fair_value.valuation_bonus` properly calculated & passed
- [ ] All 10+ test cases pass
- [ ] No new imports missing
- [ ] No regression in existing dashboard functionality
- [ ] Response format unchanged (backward compatible)
- [ ] Scoring module unchanged (not modifying formula)
- [ ] Track A modules untouched (git diff check)

---

## **Acceptance Criteria**

✅ **All of these must be true**:

1. **Scoring Identical**: 
   - Dashboard BBCA score == Endpoint BBCA score (all 10 test tickers)
   - Difference < 0.1% for all tickers
   
2. **All Components Included**:
   - Growth score visible in impact test
   - Sentiment score parsed (even if 0)
   - Valuation bonus added (~15 point difference test)
   
3. **Tests Pass**:
   - `test_dashboard_vs_endpoint_identical()` ✅
   - `test_all_parameters_included()` ✅
   - `test_valuation_bonus_impact()` ✅
   - `test_spot_check_manual()` ✅
   
4. **No Regressions**:
   - Full test suite passes (228/228 from prior W-V31)
   - No new test failures
   
5. **Code Quality**:
   - Track A modules: 0 lines diff
   - Backward compatible (response format same)
   - No breaking changes to API

---

## **Implementation Plan (Day-by-Day)**

**Day 1-2**: Understand current scoring logic
- [ ] Read `modules/scoring.py` completely
- [ ] Trace scanner.py call flow
- [ ] Trace web_app.py call flow
- [ ] Document differences

**Day 3-4**: Fix scanner.py
- [ ] Add missing parameter passing
- [ ] Import fair_value if needed
- [ ] Extract growth_score properly
- [ ] Test locally

**Day 5-6**: Write tests
- [ ] Create test file with 4 test functions
- [ ] Run tests locally (should initially fail)
- [ ] Debug until all pass

**Day 7**: Final validation & commit
- [ ] Full regression test (228 tests)
- [ ] Spot check 10 tickers manually
- [ ] Code review checklist
- [ ] Commit & push

---

## **Success Looks Like**

Before W-V35:
```
Dashboard BBCA:  72 (missing valuation bonus)
Endpoint BBCA:   78 (with valuation bonus)
↓ CONFLICT!
```

After W-V35:
```
Dashboard BBCA:  78 (valuation bonus included)
Endpoint BBCA:   78 (valuation bonus included)
↓ IDENTICAL! ✅
```

---

## **Notes for Team IDEA**

1. **This is not a feature addition** — it's a bug fix that changes dashboard scores (may be higher or lower)
2. **Communication**: Dashboard scores may change visibly — inform users this is bug fix for consistency
3. **Backward compatibility**: API response format unchanged, only score values align
4. **Follow-up**: After W-V35 passes, W-V36 (data completeness gate) will further restrict recommendations

---

## **Response Document Template**

When submitting, include:

```
# W-V35 Response: Dashboard Scoring Parity Fixed

## Summary
Fixed inconsistency where dashboard and endpoint produced different scores for same ticker.
Root cause: scanner.py missing 4 parameters (growth, sentiment, max_score, data_completeness, valuation_bonus).

## Changes
- Modified: modules/scanner.py (line XXX)
- Added: tests/test_wv35_scoring_parity.py (4 test functions)
- Impact: Dashboard scores now identical to endpoint (10+ ticker validation)

## Test Results
- Consistency test: PASS (10/10 tickers identical)
- Parameter impact test: PASS (growth/sentiment/bonus verified)
- Regression test: PASS (228/228 existing tests)
- Track A: 0 lines diff ✅

## Git Output
[git log, git status, git diff --stat here]
```

---

**Start date**: 2026-12-05  
**Target completion**: 2026-12-12 (1 week)  
**Responsible**: Team IDEA Dev 1

Ready to assign? 🚀
