# W-V35 → W-V43: AI Stock Analyst Reliability & Production Hardening

**Based on**: Comprehensive PM Audit (9 Critical Issues Found)  
**Timeline**: 10-14 weeks, 300-400 hours, 2-3 developers  
**Goal**: Transform from "screening tool" → "trusted trading decision support system"

---

## **Executive Summary**

Current system scored:
- Structure & technicals: **7/10** ✅
- Fundamental accuracy: **4/10** ⚠️
- Recommendation consistency: **3/10** ⚠️
- Trading readiness: **2/10** ❌

**After W-V35-43**, target:
- Structure & technicals: **8/10**
- Fundamental accuracy: **8/10**
- Recommendation consistency: **8/10**
- Trading readiness: **7/10** (requires human verification)

---

## **Phase 1: CRITICAL FIXES (W-V35, W-V36, W-V37)**
*Weeks 1-4, ~100 hours*

### **W-V35: Dashboard vs Endpoint Scoring Parity** 🔴 CRITICAL
**Priority**: KRITIS  
**Effort**: 1-2 weeks  
**Blocker**: Both must produce identical scores for same ticker

**Problem**: 
- `modules/scanner.py` calls `calculate_final_score()` with wrong param order
- Missing `valuation_bonus` in dashboard but included in endpoint
- Result: Dashboard ranking ≠ Endpoint detail ranking

**Solution**:
1. Fix parameter order in scanner.py
2. Ensure both paths calculate:
   - value_score (with valuations)
   - technical_score
   - risk_score
   - market_score
   - sentiment_score (from growth)
   - growth_score
   - valuation_bonus (all paths)
3. Create test: compare 10 tickers via dashboard vs endpoint → must be identical

**Acceptance**:
- [ ] Dashboard and endpoint produce identical scores
- [ ] 10+ ticker comparison tests pass
- [ ] All 10 must have score difference < 0.1%

---

### **W-V36: Data Completeness as Hard Gate** 🔴 CRITICAL
**Priority**: KRITIS  
**Effort**: 1-2 weeks  
**Blocker**: Can't recommend BUY/Strong Buy with <60% data

**Problem**:
- Stock with only PER (25% data) can get Strong Buy score 90+
- Confidence reduced but doesn't block recommendation
- Unsafe for real trading

**Solution**:
1. Define data completeness tiers:
   - **100% (All data)**: PE, PB, Div Yield, ROE, Debt, FCF, Growth
   - **75% (Most data)**: Can recommend BUY/STRONG BUY
   - **50% (Some data)**: Can recommend HOLD/ACCUMULATE only
   - **<50% (Minimal)**: AVOID or RESEARCH ONLY
2. Implement hard gates in calculate_final_score():
   ```python
   if data_completeness < 0.50:
       recommendation = "RESEARCH ONLY"
       return early
   elif data_completeness < 0.75 and recommendation == "STRONG_BUY":
       recommendation = "BUY"
   ```
3. Add data_completeness to response with breakdown:
   - Which fields are missing?
   - Why is it low? (delisted? sector not covered? data lag?)

**Acceptance**:
- [ ] Stock with <50% data cannot be BUY/STRONG_BUY
- [ ] Response includes data_completeness with field breakdown
- [ ] 5+ test cases verify gate enforcement

---

### **W-V37: Disable Narasi for Negative EPS** 🔴 CRITICAL
**Priority**: KRITIS  
**Effort**: 1 week  
**Blocker**: Can't say "Fair/Accumulate" if no profit

**Problem**:
- Valuation module correctly flags "Tidak dapat divaluasi (rugi)" for negative EPS
- But AI narasi still generates: "ACCUMULATE", "Fair value approach", "margin of safety"
- This is contradictory and dangerous

**Solution**:
1. In `modules/recommendation.py`, add check:
   ```python
   if fundamentals.earnings < 0:
       # Completely override narasi
       recommendation = "AVOID"
       action = "Wait for profitability"
       narasi = "Perusahaan belum profitable. Tunggu hingga EPS positif sebelum pertimbangan valuasi."
       return early
   ```
2. Never output narasi valuasi (fair value, margin of safety) if EPS < 0
3. Never output ACCUMULATE/BUY for loss-making stocks
4. Test dengan EXCL dan ticker rugi lainnya

**Acceptance**:
- [ ] All negative EPS stocks get AVOID recommendation
- [ ] No "Fair/Accumulate" narasi for EPS < 0
- [ ] Test with 5+ loss-making stocks

---

## **Phase 2: HIGH PRIORITY FIXES (W-V38, W-V39, W-V40)**
*Weeks 5-8, ~100 hours*

### **W-V38: Risk/Reward from Correct Entry Zone** 🟠 HIGH
**Priority**: TINGGI  
**Effort**: 2 weeks  

**Problem**:
- Entry zone calculated from support levels
- But R/R calculated from current price
- Result: Setup can show attractive buy zone but fail R/R check

**Solution**:
1. Calculate R/R from each support level:
   - Support 1: entry=S1, stop=S2, target=R1
   - Support 2: entry=S2, stop=low, target=R2
2. Output all scenarios:
   ```json
   {
     "scenarios": [
       {
         "entry": 3450,  // S1
         "stop": 3400,   // S2
         "target": 3650, // R1
         "r_r": 2.0      // (target-entry)/(entry-stop)
       },
       { ... S2 scenario }
     ]
   }
   ```
3. Recommendation only if R/R > 1.5 from ANY entry zone

**Acceptance**:
- [ ] All entry zones have corresponding R/R
- [ ] Response shows multiple scenarios
- [ ] R/R calculated from actual entry, not current price
- [ ] Test with 10 tickers

---

### **W-V39: Currency Detection Verification** 🟠 HIGH
**Priority**: TINGGI  
**Effort**: 1-2 weeks  

**Problem**:
- Uses heuristic ratio (stock price vs EPS) to detect USD vs IDR
- Can misdetect, causing wrong PER, PBV, margin of safety

**Solution**:
1. Add explicit currency field to `info` from yfinance:
   ```python
   info['currency'] = yf.Ticker(ticker).info.get('currency', 'IDR')
   ```
2. If currency available, use it directly (no heuristic)
3. If unavailable, default to IDR for .JK, USD for others
4. Add warning if currency had to be assumed

**Acceptance**:
- [ ] Currency explicitly fetched from yfinance
- [ ] No heuristic conversion for detected currency
- [ ] Warning shown if currency guessed
- [ ] Test with 20+ stocks across regions

---

### **W-V40: Data Freshness & Timestamps** 🟠 HIGH
**Priority**: TINGGI  
**Effort**: 1 week  

**Problem**:
- Fundamental cached 24h without refresh
- Response doesn't show data age
- User doesn't know if data is fresh or stale

**Solution**:
1. Add timestamp fields to response:
   ```json
   {
     "analysis": { ... },
     "data_freshness": {
       "fundamental_data_age_hours": 2,
       "price_data_age_minutes": 5,
       "cache_expires_at": "2026-12-06T04:00:00Z",
       "is_stale": false,
       "warning": null
     }
   }
   ```
2. Add warning if:
   - Fundamental > 24h old
   - Price > 1h old (EOD) or > 15min old (intra-day)
3. Add cache-control header to prevent browser caching
4. Add `/api/cache-bust?ticker=BBCA` endpoint for manual refresh

**Acceptance**:
- [ ] All responses include data_freshness object
- [ ] Timestamps accurate (not generated, actual fetch time)
- [ ] Stale warnings triggered correctly
- [ ] Cache-bust endpoint works

---

## **Phase 3: MEDIUM PRIORITY (W-V41, W-V42, W-V43)**
*Weeks 9-14, ~100 hours*

### **W-V41: Support/Resistance ATR Validation** 🟡 MEDIUM
**Priority**: SEDANG  
**Effort**: 2-3 weeks  

Enhance S/R from mechanical -5%/+5% to validation-based:
- ATR-based stops
- Tick size validation
- Multiple support touches
- Volume profile
- Gap risk checking

---

### **W-V42: Backtest Framework with Fees/Slippage** 🟡 MEDIUM
**Priority**: SEDANG  
**Effort**: 2-3 weeks  

Build point-in-time backtest:
- Include fees, slippage, tax
- Walk-forward validation
- Benchmark vs IHSG
- Hit rate reporting
- Drawdown analysis

---

### **W-V43: CI/CD & Pytest Environment Setup** 🟡 MEDIUM
**Priority**: SEDANG  
**Effort**: 1-2 weeks  

- Setup pytest in venv
- Create automated test suite
- CI pipeline integration
- Coverage reporting
- Validation gates

---

## **Testing Strategy**

Each task has:
1. **Unit tests** (function-level)
2. **Integration tests** (workflow-level)
3. **Validation tests** (against known good data)
4. **Regression tests** (all prior features still work)

---

## **Deployment Gating**

PR can only merge if:
- [ ] All acceptance criteria met
- [ ] No regressions in existing tests
- [ ] Track A modules untouched
- [ ] Data_completeness correctly enforced
- [ ] Narasi consistent with recommendation

---

## **Post-Completion Usage**

After W-V35-43 complete:

**✅ CAN USE FOR**:
- Screening awal
- Melihat tren teknikal
- Membandingkan valuasi
- Watchlist management
- Research starting point
- Entry/stop/target suggestions (with verification)

**⚠️ VERIFY MANUALLY BEFORE**:
- Entry execution
- Position sizing
- Final BUY/SELL decision
- Risk/reward analysis

**❌ NEVER USE FOR**:
- Algorithmic trading without human gate
- Sole basis for portfolio allocation
- Predicting profit targets
- Ignoring other analysis

---

## **Success Metrics**

| Metric | Before | After | Target |
|--------|--------|-------|--------|
| Scoring consistency | 60% | 100% | 100% ✅ |
| Data completeness gate | None | Enforced | 100% ✅ |
| Risk/reward accuracy | 70% | 95% | 95% ✅ |
| Data freshness shown | No | Yes | 100% ✅ |
| Backtest proof | None | Full | Complete ✅ |
| Reliability score | 2/10 | 7/10 | 7/10 ✅ |

---

**Timeline: 10-14 weeks**  
**Investment: 300-400 hours**  
**Team: 2-3 developers**  
**Result: Production-ready decision support (not automated trading)**
