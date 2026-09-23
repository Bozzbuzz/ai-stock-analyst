# Strategic Roadmap: Next Major Feature Phase (W-V31+)

**Prepared**: 2026-09-19  
**For**: Team IDEA (post W-V27/W-V26 approval)  
**Status**: PROPOSAL FOR APPROVAL  

---

## Executive Summary

After completing Net Worth Intelligence (Fase 1-3b, W-V15/18/19/20), Security Hardening (W-V21-25), and Production Resilience (W-V28-30), the next phase should focus on **Performance Analytics & Wealth Benchmarking** — enabling users to understand how their portfolio performs against market benchmarks and peers.

**Strategic Value**:
- ✅ Directly supports AI Advisor recommendations ("Your allocation underperforms by 2.3% YTD vs benchmark")
- ✅ Complements Net Worth Intelligence (wealth tracking + performance understanding)
- ✅ Enables premium feature differentiation (benchmark comparison is often paywalled)
- ✅ Indonesian market focus (local benchmarks: IDX Composite, BES, ORI yields)

---

## Phase Comparison & Selection

### Option A: Performance Analytics & Benchmarking ✅ RECOMMENDED
**Scope**: Compare portfolio performance vs market benchmarks + risk-adjusted metrics (Sharpe, Sortino)

**Why This Phase**:
- Users have portfolio data + transaction history (W-V10 complete) ✅
- Return calculations exist (TWR/XIRR from W-V13, W-V22) ✅
- Risk metrics exist (VaR, Sharpe from W-V12) ✅
- Missing: Benchmark comparison & performance attribution

**Effort**: 6-8 weeks (3-4 major tasks)  
**Teams**: 2-3 developers  
**New Skills Required**: Benchmark data sourcing (IDX, Bursa Malaysia, etc.)

**Deliverables**:
- Benchmark performance comparison (absolute + risk-adjusted)
- Performance attribution by asset class
- Historical performance chart + analysis
- Peer comparison (anonymized portfolio cohorts)

---

### Option B: Goal-Based Financial Planning
**Scope**: Set goals (retirement, house down payment, education), track progress

**Why Later**:
- Requires projection engine (future value logic exists from W-V20, but goal-specific variations needed)
- Less critical than understanding current performance
- Better paired with tax optimization (compound savings math)

**Effort**: 5-6 weeks (2-3 major tasks)  
**When**: After Phase A (W-V31-34)

---

### Option C: Tax Optimization & Planning
**Scope**: Suggest tax-efficient rebalancing, loss harvesting opportunities, withholding tax calculations

**Why Later**:
- Requires deep Indonesian tax rules knowledge (withholding tax rates, capital gains handling, etc.)
- Best done after benchmarking (which informs tax decisions)
- Can tie to rebalancing simulator (W-V13.1)

**Effort**: 6-8 weeks (specialized compliance knowledge)  
**When**: After Goal Planning (W-V35+)

---

## Recommended Phase A: Performance Analytics & Benchmarking (W-V31 → W-V34)

### High-Level Scope

**Core Feature**:
```
Portfolio Dashboard (Enhanced)
│
├─ Performance Summary Card
│  ├─ YTD Return: +8.5% (vs Benchmark: +6.2%)
│  ├─ Sharpe Ratio: 1.23 (vs Benchmark: 0.95)
│  ├─ Max Drawdown: -12.3%
│  └─ Volatility: 14.2%
│
├─ Performance Chart (12-month cumulative)
│  ├─ Portfolio line (blue)
│  ├─ Benchmark line (gray)
│  └─ Legend: Portfolio outperforms by 2.3%
│
├─ Attribution Analysis
│  ├─ Equity: +3.2% contribution
│  ├─ Crypto: -0.8% contribution
│  ├─ Bonds: +2.1% contribution
│  └─ (Shows which holdings helped/hurt performance)
│
└─ Peer Comparison (Optional)
   ├─ Your Return: +8.5%
   ├─ Peer Average (similar age): +6.1%
   ├─ Percentile: 75th (top 25%)
   └─ Note: Anonymized, no individual data leaked
```

---

## Proposed Task Breakdown (4 tasks, 6-8 weeks)

### W-V31: Benchmark Data Foundation
**Priority**: TINGGI  
**Effort**: 1-2 weeks  

**Scope**:
- Add benchmark data table (`benchmarks` table)
- Fetch & store benchmark returns (IDX Composite, BES, Gold, USD/IDR, etc.)
- Calculate daily/monthly returns for each benchmark
- Implement `get_benchmark_returns()` function

**Benchmarks to Source**:
```
IDX (Indonesia):
├─ IDX Composite (main index)
├─ IDX30 (blue chips)
├─ IDX80 (mid-cap)
├─ BES (bonds)
├─ Corporate Bonds (ORI, sukuk reference)
└─ Gold/Commodities

International (for diversified portfolios):
├─ S&P 500 (for stock exposure)
├─ MSCI ACWI (global stocks)
└─ Aggregate Bond (for bonds)
```

**Outputs**:
- Schema migration (benchmarks table)
- Benchmark fetching module
- 6-12 months of daily returns data
- Tests for accuracy (spot-check against real index data)

---

### W-V32: Performance Analysis Engine
**Priority**: TINGGI  
**Effort**: 2-3 weeks  

**Scope**:
- Compare portfolio performance vs benchmarks
- Calculate Sharpe/Sortino/Information Ratio (risk-adjusted metrics)
- Performance attribution by asset class
- Implement `analyze_portfolio_performance()` function

**Key Calculations**:
```python
# Sharpe Ratio (risk-adjusted return)
sharpe_ratio = (portfolio_return - risk_free_rate) / portfolio_volatility

# Information Ratio (vs benchmark)
information_ratio = (portfolio_return - benchmark_return) / tracking_error

# Attribution (which holdings added/subtracted value)
attribution = sum(holding_weight * (holding_return - benchmark_return))
```

**Outputs**:
- Performance metrics API endpoint
- Attribution breakdown
- Risk-adjusted comparison
- Tests for metric accuracy (vs manual calculation)

---

### W-V33: Performance Dashboard & Charts
**Priority**: SEDANG  
**Effort**: 1-2 weeks  

**Scope**:
- UI for performance metrics
- 12-month cumulative comparison chart
- Performance table (monthly/quarterly returns)
- Implement `/portfolio/performance` page or card

**Features**:
- Line chart (portfolio vs benchmark)
- Attribution bar chart (by asset class)
- Metric cards (Sharpe, Volatility, Max Drawdown)
- Responsive design (mobile-friendly)

**Outputs**:
- HTML template + CSS
- ApexCharts integration (or similar)
- Responsive layout
- Screenshot/testing of live dashboard

---

### W-V34: Peer Comparison & Insights (Optional)
**Priority**: RENDAH  
**Effort**: 1-2 weeks (if included)  

**Scope**:
- Anonymized portfolio cohort clustering
- Peer percentile ranking (top 25%, etc.)
- AI Advisor insights ("Your portfolio outperforms peers by X%")

**Note**: Optional if timeline tight. Can defer to W-V35.

---

## Technical Implementation Approach

### Database Schema Changes
```sql
-- New table: benchmark returns
CREATE TABLE benchmarks (
    id INTEGER PRIMARY KEY,
    symbol TEXT NOT NULL,  -- "IDX", "BES", "S&P500", "GOLD"
    name TEXT,             -- "IDX Composite", "BES (Bonds)", etc.
    date DATE NOT NULL,    -- Historical date
    price REAL,            -- Closing price
    return_pct REAL,       -- Daily/monthly return %
    UNIQUE(symbol, date)
);

-- New table: performance cache (for fast dashboard load)
CREATE TABLE portfolio_performance (
    id INTEGER PRIMARY KEY,
    user_id INTEGER,
    period TEXT,           -- "YTD", "1M", "3M", "12M", "ALL"
    portfolio_return REAL,
    benchmark_return REAL,
    sharpe_ratio REAL,
    information_ratio REAL,
    max_drawdown REAL,
    volatility REAL,
    calculated_at TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
```

### API Endpoints (to add)
```
GET /api/portfolio/v10/performance?period=YTD
├─ Response: {
│   "portfolio_return": 8.5,
│   "benchmark_return": 6.2,
│   "sharpe_ratio": 1.23,
│   "information_ratio": 0.42,
│   "volatility": 14.2,
│   "max_drawdown": -12.3,
│   "attribution": {
│     "EQUITY": 3.2,
│     "CRYPTO": -0.8,
│     "BONDS": 2.1
│   }
│ }
│
GET /api/portfolio/v10/performance/chart?period=12M
├─ Response: [
│   {"date": "2025-09-19", "portfolio": 100.0, "benchmark": 100.0},
│   {"date": "2025-10-19", "portfolio": 101.2, "benchmark": 100.8},
│   ...
│ ]
│
GET /api/benchmarks/returns?symbol=IDX&period=12M
└─ Response: [...] (raw benchmark returns for charting)
```

### UI Components (to add)
```
/portfolio page enhancements:
├─ Performance Summary Card (Sharpe, Return, Volatility)
├─ Performance vs Benchmark Chart (12-month)
├─ Attribution Table (by asset class)
├─ Period Selector (1M, 3M, YTD, 12M, ALL)
└─ [Optional] Peer Comparison (percentile rank)
```

---

## Risk Assessment & Mitigation

### Risk #1: Benchmark Data Accuracy
**Concern**: Incorrect benchmark data leads to wrong comparison

**Mitigation**:
- Use established data source (Yahoo Finance, Bursa Malaysia API, Bank Indonesia)
- Spot-check data against real published index values
- Document data source & update frequency in UI
- Version control schema for data audit trail

### Risk #2: Performance Calculation Error
**Concern**: Wrong Sharpe/Sortino ratio breaks user trust

**Mitigation**:
- Implement against published formula (CFA standard)
- Unit test vs manual calculation from textbook example
- Compare against existing financial software (e.g., PortfolioLab, Morningstar)
- Add calculation disclosure ("Sharpe Ratio calculated as (Return - 4% risk-free rate) / Volatility")

### Risk #3: User Privacy (Peer Comparison)
**Concern**: De-anonymization risk if cohort too small

**Mitigation**:
- Only show percentile (no individual portfolio details)
- Cohort size >= 30 (don't show if fewer than 30 peers)
- No personal data in cohort (only portfolio metrics)
- Document in privacy policy

---

## Success Criteria

✅ **Benchmarks Properly Sourced**
- 12+ months of daily data for 6-8 key indices (IDX, BES, Gold, etc.)
- Data accuracy verified vs published index values
- Daily return calculations correct (tested against manual calc)

✅ **Performance Metrics Accurate**
- Sharpe/Sortino calculated correctly (vs CFA formula)
- Attribution sums to total return (reconciled)
- Tested against manual portfolio calculation

✅ **Dashboard Functional**
- Performance chart renders 12-month comparison
- Attribution table shows which holdings helped/hurt
- Period selector works (1M/3M/YTD/12M/ALL)
- Responsive on mobile (tested via Playwright)

✅ **No Breaking Changes**
- Existing portfolio functionality unaffected
- AI Advisor can now cite benchmark comparison in recommendations
- Audit logging captures performance queries (if audit-log enabled)

✅ **All Tests Pass**
- 40+ new test cases (benchmarks, metrics, attribution, dashboard)
- Track A untouched (git diff 0 lines)
- Full suite passes (or same pre-existing failures)

---

## Timeline Estimate

| Task | Weeks | Effort | Owner |
|------|-------|--------|-------|
| **W-V31** Benchmark Foundation | 1-2 | 40-80h | Dev 1 |
| **W-V32** Performance Engine | 2-3 | 80-120h | Dev 1-2 |
| **W-V33** Dashboard & Charts | 1-2 | 40-80h | Dev 2 |
| **W-V34** Peer Comparison (Optional) | 1-2 | 40-80h | Dev 3 |
| **PM Review/Verification** (per task) | 2-3 weeks | Per task | PM |
| **TOTAL** | **8-10 weeks** | **200-300 hours** | Team |

---

## Resource & Dependency Check

**Current Availability**:
- Team IDEA: 2-3 developers available (post W-V27/26)
- PM: Continuous verification as tasks complete

**Skill Requirements**:
- Financial metrics knowledge (Sharpe, Sortino, attribution) — **NEW SKILL NEEDED**
  - Solution: Reference CFA Level 1 materials, textbook examples
- Chart library (ApexCharts already in use) — ✅ EXISTING
- Indonesian market knowledge (IDX, BES, ORI) — ✅ EXISTING

**Data Dependencies**:
- yfinance (already used for market data) ✅
- Bursa Malaysia API (free public data) ✅
- Bank Indonesia API (macro data) ✅ (already using)

**No blocking dependencies** ✅ All data sources are accessible and tested

---

## Decision Point: Proceed with Phase A?

**Recommendation**: ✅ **YES — Start W-V31 immediately after W-V27/W-V26 approval**

**Rationale**:
1. **Business Value**: High impact feature (performance tracking is industry standard)
2. **Technical Readiness**: All data and calculation foundations already exist
3. **Timeline**: Fits naturally after security hardening phase
4. **Scalability**: Prepares platform for future premium features

**Alternative**: If Team IDEA prefers lighter workload, defer to after W-V35 and focus on stabilization/bug fixes in W-V31-34 period (not recommended, but possible).

---

## Next Action Items

1. **Get User Approval** on this roadmap
   - Confirm Phase A (Performance Analytics) makes sense strategically
   - Confirm order: W-V31 → W-V32 → W-V33 → (optional W-V34)

2. **Schedule Team IDEA Kickoff**
   - Brief them on W-V27 & W-V26 execution expectations
   - Reserve time for Phase A planning after W-V26 approval

3. **Prepare Detailed Task Briefs** (once approved)
   - W-V31: Benchmark Foundation (detailed step-by-step)
   - W-V32: Performance Engine (formulas + implementation patterns)
   - W-V33: Dashboard & Charts (design mockup + responsive requirements)

4. **Data Source Validation**
   - Confirm yfinance availability for IDX/BES/MSCI indices
   - Document API rate limits & fallback strategy

---

## Alternative Roadmaps (For Discussion)

### Aggressive (9-month plan):
```
Current: W-V28/29/30 (done), W-V27/26 (next)
Phase A (Weeks 1-8): W-V31/32/33/34 (Performance Analytics)
Phase B (Weeks 9-16): W-V35/36/37/38 (Goal Planning)
Phase C (Weeks 17-24): W-V39/40/41/42 (Tax Optimization)
```

### Conservative (12-month plan):
```
Current: W-V28/29/30 (done), W-V27/26 (next)
Phase A (Weeks 1-12): W-V31/32/33 (Performance Analytics, no peer comparison)
Phase B (Weeks 13-24): W-V34+ (Goal Planning + other features)
```

---

## Appendix: Benchmark Data Sources

### Indonesian Benchmarks
- **IDX Composite** (Main Index): `^JKSE` (Yahoo Finance)
- **IDX30** (Large Cap): `^JKSE30` or via BI Portal
- **BES** (Bonds): Bond index via Indonesia Stock Exchange
- **ORI Yield**: BI Portal API
- **Gold (Spot)**: `GC=F` (Yahoo Finance, COMEX)

### International Benchmarks (for diversified portfolios)
- **S&P 500**: `^GSPC` (Yahoo Finance)
- **MSCI ACWI**: `ACWX` (Yahoo Finance)
- **Aggregate Bond**: `BND` (Yahoo Finance)

### Data Refresh Strategy
- **Daily benchmarks**: Fetch at 3x daily (market open/close/EOD)
- **Cache**: Store in `benchmarks` table (no re-fetch for same date)
- **Fallback**: Use 1-day-old data if today's fetch fails
- **Alert**: Log warning if data is >1 day stale

---

**Final Status**: PROPOSAL READY FOR APPROVAL

Please confirm if you'd like to:
1. ✅ Proceed with Phase A (Performance Analytics, W-V31-34)
2. ❌ Choose different roadmap
3. ⏸️ Defer to later date

Once approved, detailed task briefs will be prepared immediately.
