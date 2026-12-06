# W-V31: Benchmark Data Foundation
## Phase A Kickoff — Performance Analytics & Benchmarking Sprint

**Prepared**: 2026-09-23  
**Phase**: Phase A (W-V31 → W-V32 → W-V33 → W-V34)  
**Priority**: TINGGI  
**Effort**: 40-80 hours (1-2 weeks)  
**Owner**: Team IDEA (Dev 1)  
**Dependency**: None (can start immediately after this brief approval)

---

## Executive Summary

W-V31 establishes the benchmark data layer that enables portfolio performance comparison. This task creates:

1. **Database schema** for storing benchmark returns (IDX, BES, Gold, S&P500, etc.)
2. **Benchmark fetching module** to source historical daily returns via yfinance
3. **Return calculation engine** for accurate daily/monthly benchmark metrics
4. **Data validation & testing** to ensure accuracy against published index values

Once approved, W-V31 unblocks W-V32 (Performance Analysis Engine) which will use these benchmarks for Sharpe ratio calculations and performance attribution.

---

## Detailed Scope

### 1. Database Schema Changes

Add two new tables to `database/schema.sql`:

#### Table: `benchmarks`
Store daily closing prices and returns for each benchmark symbol.

```sql
CREATE TABLE benchmarks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,           -- "IDX", "BES", "S&P500", "GOLD", "IDX30", "MSCI_ACWI"
    name TEXT NOT NULL,             -- "IDX Composite", "BES (Indonesia Bonds)", etc.
    date DATE NOT NULL,             -- Historical date (YYYY-MM-DD)
    price REAL NOT NULL,            -- Closing price on that date
    return_pct REAL,                -- Daily return % (calculated as (price_today - price_yesterday) / price_yesterday * 100)
    source TEXT DEFAULT 'yfinance', -- Data source label
    fetched_at TIMESTAMP,           -- When this data was fetched
    UNIQUE(symbol, date),           -- Prevent duplicate data for same symbol+date
    FOREIGN KEY (symbol) REFERENCES benchmark_symbols(symbol)
);

CREATE TABLE benchmark_symbols (
    symbol TEXT PRIMARY KEY,
    name TEXT NOT NULL,             -- Display name
    ticker TEXT NOT NULL,           -- Yahoo Finance ticker (e.g., "^JKSE", "GC=F")
    category TEXT,                  -- "IDX_Indonesia", "Bonds", "Gold", "Equity_Global"
    is_active INTEGER DEFAULT 1,    -- 1 = actively fetch, 0 = archived
    last_fetched_date DATE,         -- Most recent successful fetch
    fetch_error TEXT,               -- Last error message if fetch failed
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);
```

**Benchmark Symbols to Initialize** (see Section 4: Appendix for full list):

| Symbol | Name | Ticker | Category |
|---|---|---|---|
| IDX | IDX Composite | ^JKSE | IDX_Indonesia |
| IDX30 | IDX 30 (Large Cap) | ^JKSE30 | IDX_Indonesia |
| BES | BES (Bonds) | TBD* | Bonds |
| GOLD | Gold Spot | GC=F | Commodity |
| S&P500 | S&P 500 | ^GSPC | Equity_Global |
| MSCI_ACWI | MSCI ACWI | ACWX | Equity_Global |

*Note: BES data may require special handling; see Section 3.2 (Data Source Validation)*

**Tasks**:
- [ ] Add `benchmarks` table with UNIQUE constraint on (symbol, date)
- [ ] Add `benchmark_symbols` reference table with initialization script
- [ ] Migration script to populate `benchmark_symbols` with 6 core benchmarks
- [ ] Index on `(symbol, date)` for fast lookups (W-V32 will query these heavily)

---

### 2. Benchmark Fetching Module

Create new file: `modules/performance/benchmark_fetcher.py`

This module handles:
- Fetching historical benchmark data from yfinance
- Calculating daily/monthly returns
- Storing to database with error handling
- Fallback logic if fetch fails

#### Function: `fetch_benchmark_data(symbol, start_date, end_date, force_refresh=False)`

```python
def fetch_benchmark_data(symbol: str, start_date: str, end_date: str, force_refresh=False) -> dict:
    """
    Fetch benchmark returns for a given symbol and date range.
    
    Args:
        symbol: Benchmark symbol ("IDX", "BES", "S&P500", etc.)
        start_date: "YYYY-MM-DD" (e.g., "2024-09-01")
        end_date: "YYYY-MM-DD" (e.g., "2026-09-23")
        force_refresh: If True, ignore cache and re-fetch from yfinance
    
    Returns:
        {
            "symbol": "IDX",
            "name": "IDX Composite",
            "total_records": 504,
            "data_points": [
                {"date": "2024-09-01", "price": 7234.56, "return_pct": 0.23},
                {"date": "2024-09-02", "price": 7245.12, "return_pct": 0.15},
                ...
            ],
            "fetch_status": "success",
            "data_source": "yfinance",
            "fetch_timestamp": "2026-09-23T14:30:00Z"
        }
    
    Raises:
        BenchmarkFetchError: If yfinance unavailable or data invalid
    """
```

**Implementation Notes**:

1. **Yahoo Finance Mapping**: Use these tickers:
   - IDX → `^JKSE` (IDX Composite)
   - IDX30 → `^JKSE30` (IDX 30)
   - S&P500 → `^GSPC`
   - GOLD → `GC=F` (COMEX Gold)
   - MSCI_ACWI → `ACWX`
   - BES → Special handling (see Section 3.2)

2. **Return Calculation**:
   ```python
   daily_return_pct = ((price_today - price_yesterday) / price_yesterday) * 100
   ```
   Store as decimal (e.g., 0.23 for +0.23%)

3. **Error Handling** (Exponential Backoff Pattern):
   - If fetch fails, retry with 1s → 2s → 4s delays
   - If all retries fail, raise `BenchmarkFetchError` with clear message
   - Log each attempt and final status

4. **Database Storage**:
   - Use UPSERT pattern: `INSERT OR REPLACE INTO benchmarks (...)`
   - Only insert if data is NEW (not already cached)
   - Update `benchmark_symbols.last_fetched_date` after successful fetch

5. **Data Validation**:
   - Check that returns are within reasonable range (-30% to +30% daily is plausible)
   - Reject if `price <= 0` or `return_pct` is NaN
   - Log validation failures without crashing

#### Function: `get_benchmark_returns(symbol, period_days=365)`

```python
def get_benchmark_returns(symbol: str, period_days: int = 365) -> dict:
    """
    Retrieve cached benchmark returns for a symbol from database.
    Falls back to cache if yfinance unavailable.
    
    Returns:
        {
            "symbol": "IDX",
            "period_days": 365,
            "data": [
                {"date": "2025-09-23", "price": 7456.23, "return_pct": 0.18},
                ...
            ],
            "is_stale": false,
            "data_age_seconds": 43200,  # 12 hours old
            "cache_source": "database"
        }
    """
```

---

### 3. Initial Data Load

On first deployment, populate 12 months of historical data for all benchmarks.

#### 3.1 Automated Data Seeding

Create script: `scripts/seed_benchmarks.py`

```python
# Usage: python scripts/seed_benchmarks.py
# 
# Fetches last 12 months of data for all benchmarks from yfinance
# Stores to database/users.db
# 
# Expected output:
# ✓ IDX: 252 trading days fetched (2024-09-23 to 2025-09-23)
# ✓ BES: 252 trading days fetched
# ✓ S&P500: 252 trading days fetched
# ✓ GOLD: 252 trading days fetched
# ✓ MSCI_ACWI: 252 trading days fetched
# 
# Total: 1260 records inserted into benchmarks table
```

**Data Quality Checks**:
- [ ] No missing dates (allow weekends/holidays, but validate consecutive trading days)
- [ ] All prices > 0
- [ ] Return calculations match manual spot-checks
- [ ] Database rows match expected count (~250-260 rows per benchmark for 1 year)

#### 3.2 Data Source Validation

**Indonesian Benchmarks** (IDX, IDX30, BES):

For **IDX Composite** (`^JKSE`): ✅ Confirmed available via yfinance
- Example: `yfinance.download("^JKSE", start="2024-09-01", end="2026-09-23")`
- Typical range: 7000-7500 points (mid-2025)

For **IDX30** (`^JKSE30`): ✅ Confirmed available via yfinance
- Typically higher returns than IDX Composite (large cap bias)

For **BES (Bonds Index)**: ⚠️ **RESEARCH REQUIRED**
- Yahoo Finance does NOT have official BES ticker
- **Options**:
  1. Use **nearest proxy**: Indonesia bond ETFs like `IBOND.JK` (iShares Indonesia Bond ETF) if available
  2. Use **fixed spread model**: BES return ≈ baseline + 2% (low volatility bonds)
  3. Use **SBI (State Bank Indonesia) rate** as fallback: Historical BI 7-Day Reverse Repo rates
  4. **Defer to W-V32**: If source unavailable, document as TODO and use zero-risk-free-rate assumption temporarily

**Decision for W-V31**: 
- ✅ Implement for IDX, IDX30, S&P500, GOLD, MSCI_ACWI (5 benchmarks confirmed)
- ⏳ For BES: Document data source challenge in response and suggest W-V32 to handle via BI API integration or simplified bond model

---

### 4. Testing Requirements

#### 4.1 Unit Tests

File: `tests/test_wv31_benchmark_data_foundation.py`

**Test Coverage** (target: 20+ tests):

```python
# Database Schema Tests
- test_benchmark_symbols_table_created()
- test_benchmarks_table_created_with_unique_constraint()
- test_benchmark_symbol_initialization_script()

# Fetching Tests
- test_fetch_benchmark_data_idex_success()
- test_fetch_benchmark_data_sp500_success()
- test_fetch_benchmark_data_gold_success()
- test_fetch_benchmark_data_invalid_symbol_raises_error()
- test_fetch_benchmark_data_network_error_retries_with_backoff()
- test_fetch_benchmark_data_network_all_retries_fail_raises_error()
- test_fetch_benchmark_data_respects_force_refresh_flag()
- test_fetch_benchmark_data_caches_results_to_database()

# Return Calculation Tests
- test_daily_return_calculation_accuracy()
- test_daily_return_calculation_first_datapoint_is_none()
- test_return_calculation_handles_zero_price_gracefully()
- test_return_calculation_reasonable_range_validation()

# Get Benchmark Tests
- test_get_benchmark_returns_from_cache()
- test_get_benchmark_returns_includes_stale_flag()
- test_get_benchmark_returns_period_days_filtering()

# Integration Tests
- test_seed_benchmarks_script_populates_database()
- test_seed_benchmarks_creates_12_months_data()
- test_benchmark_data_spot_check_idex_vs_published_values()

# Error Handling
- test_fetch_handles_missing_data_gracefully()
- test_fetch_logs_validation_failures()
```

#### 4.2 Integration Tests

- [ ] Run `pytest -v tests/test_wv31_benchmark_data_foundation.py` → **All 20+ tests PASS**
- [ ] Run full test suite `pytest -v` → **Regression check: no new failures**
- [ ] Track A integrity check: `git diff modules/scoring.py modules/risk.py modules/recommendation.py modules/market_regime.py` → **0 lines changed**

#### 4.3 Spot-Check Validation

Manually verify data accuracy against published values:

```
IDX Composite (^JKSE):
  - 2026-09-23: Expected ~7300-7400 range → Actual: ✓ [Check via yfinance]
  - 2024-09-23: Expected ~7000-7100 range → Actual: ✓ [Check via archived data]
  
S&P500 (^GSPC):
  - 2026-09-23: Expected ~5500-5700 range → Actual: ✓ [Check via yfinance]
  
GOLD (GC=F):
  - 2026-09-23: Expected $2300-2500/oz → Actual: ✓ [Check via yfinance]
```

---

## Implementation Plan

### Phase 1: Database Schema (Day 1-2)

- [ ] Create migration file `database/migrations/007_add_benchmarks_tables.sql`
- [ ] Add `benchmark_symbols` table with initialization INSERT statements
- [ ] Add `benchmarks` table with proper constraints and indexes
- [ ] Test migration: `python scripts/migrate.py` → Success
- [ ] Verify `data/users.db` contains new tables: `sqlite3 data/users.db ".tables"`

### Phase 2: Fetching Module (Day 3-5)

- [ ] Create `modules/performance/benchmark_fetcher.py`
- [ ] Implement `fetch_benchmark_data()` with exponential backoff retry logic
- [ ] Implement `get_benchmark_returns()` with caching from database
- [ ] Add error handling and logging for all failure modes
- [ ] Write unit tests (15+ test cases for fetching)
- [ ] Test with live yfinance: `python -c "from modules.performance.benchmark_fetcher import fetch_benchmark_data; print(fetch_benchmark_data('IDX', '2026-01-01', '2026-09-23'))"`

### Phase 3: Data Seeding & Validation (Day 6-7)

- [ ] Create `scripts/seed_benchmarks.py`
- [ ] Run seed script: `python scripts/seed_benchmarks.py`
- [ ] Verify data loaded: `sqlite3 data/users.db "SELECT COUNT(*) FROM benchmarks;"`
- [ ] Spot-check accuracy against published values (manual verification)
- [ ] Write integration test for seed script
- [ ] Document any data quality issues discovered

### Phase 4: Testing & Verification (Day 8-10)

- [ ] All 20+ unit tests pass: `pytest -v tests/test_wv31_benchmark_data_foundation.py` → ✓
- [ ] Full test suite passes (regression): `pytest -v` → ✓ (allow 2 pre-existing failures from W-V17 sandbox)
- [ ] Track A unchanged: `git diff modules/scoring.py modules/risk.py modules/recommendation.py modules/market_regime.py` → 0 lines
- [ ] Prepare response document with raw output

---

## Acceptance Criteria

✅ **Database Schema Complete**
- `benchmarks` table with proper schema and constraints
- `benchmark_symbols` reference table with 6 core benchmarks initialized
- Index on (symbol, date) created

✅ **Fetching Module Implemented**
- `fetch_benchmark_data()` function working (exponential backoff retry)
- `get_benchmark_returns()` function working (database cache)
- Error handling for network failures and invalid data
- Proper logging of fetch attempts and results

✅ **12+ Months of Historical Data Loaded**
- 5 benchmarks with 250-260 trading days each = ~1250 total records
- All daily returns calculated correctly
- Spot-checked against published index values (IDX, S&P500, GOLD)

✅ **All Tests Pass**
- 20+ unit tests pass
- Full test suite regression check passes (or same pre-existing failures)
- Track A integrity: 0 lines changed to protected modules

✅ **Documentation**
- Response includes raw `git log`, `git status`, `git diff --stat`
- Data source documentation for each benchmark
- Known limitations documented (e.g., BES data source strategy)

---

## Dependencies & Blockers

**No blocking dependencies** ✅

- yfinance library already in use (W-V26/28 verified it works)
- Database schema migration system already in place (used by W-V10+)
- No changes to Track A modules required

---

## Estimated Effort Breakdown

| Phase | Effort | Notes |
|---|---|---|
| Database Schema | 8-10 hours | Migration file + 2 tables + initialization |
| Fetching Module | 20-30 hours | Retry logic, error handling, caching |
| Data Seeding | 5-10 hours | Script + validation + spot-checks |
| Testing | 15-20 hours | Unit tests, integration, regression checks |
| **TOTAL** | **48-70 hours** | 1-2 weeks for single developer |

---

## Success Definition

Upon completion and PM approval, W-V31 should enable the following scenario:

**Team IDEA can now**:
1. Query 12 months of IDX Composite historical daily returns
2. Query S&P 500 returns for diversified portfolios
3. Query GOLD commodity returns
4. Calculate accurate daily returns for all benchmarks
5. Compare portfolio daily returns against benchmark returns (foundation for W-V32)

**Example W-V32 Dependency** (not scope of W-V31, but shows the purpose):
```python
# W-V32 will use this:
benchmark_returns = get_benchmark_returns("IDX", period_days=365)
portfolio_returns = calculate_portfolio_returns(user_id, period_days=365)

# Then calculate Sharpe Ratio:
sharpe = (avg(portfolio_returns) - risk_free_rate) / std(portfolio_returns)
```

---

## Notes for Team IDEA

1. **yfinance Reliability**: We know yfinance works from W-V26/28 usage. If you hit network issues during testing, use exponential backoff (already done in W-V28 as pattern to follow).

2. **BES Data Challenge**: This is a known research gap. Document your findings in the response, and don't let it block W-V31 approval. W-V32 or a future task can integrate BI API for bond benchmarks.

3. **Spot-Check Discipline**: When you load 12 months of data, manually verify at least 3-5 data points per benchmark against published index values (e.g., IDX Composite closing on 2025-12-31). This builds confidence in data quality.

4. **Performance Consideration**: With 1250+ records in `benchmarks` table, ensure your queries in W-V32 use the (symbol, date) index. Test query performance: `EXPLAIN QUERY PLAN SELECT * FROM benchmarks WHERE symbol='IDX' AND date BETWEEN '2025-01-01' AND '2026-09-23'`.

5. **Next Task (W-V32) Preview**: Once W-V31 is approved, W-V32 will build on this to calculate Sharpe/Sortino/Information Ratio. Start thinking about risk-free rate assumption (currently using 4% in comments, but verify for Indonesian market).

---

## References

- Strategic Roadmap: `/pm/2026-09-19-next-major-feature-roadmap.md` (Lines 106-138)
- Prior Benchmark Fetching Pattern: `modules/market_intelligence.py` (W-V28 exponential backoff logic)
- Performance Metrics Context: `/pm/2026-09-19-next-major-feature-roadmap.md` (Lines 150-160)

---

**Status**: BRIEF READY FOR TEAM IDEA KICKOFF

Please confirm once Team IDEA begins work, and follow up with response document showing:
1. `git log --oneline` for W-V31 commits
2. `git status` (should be clean)
3. `git diff --stat` for Track A validation
4. `pytest -v tests/test_wv31_benchmark_data_foundation.py` output
5. Data sample verification (3-5 spot-checks)
