# Brief Task: W-V26 — Market Intelligence: "Live" Data That's Actually Static/Fake (TINGGI)

**Task ID**: W-V26  
**Priority**: TINGGI (High)  
**Complexity**: SEDANG (Medium)  
**Estimated Effort**: 5-7 hours  
**Deadline**: ASAP (after W-V28/29/30 PM verification, parallel with W-V27)  

---

## Executive Summary

**The Problem**:
Market Intelligence dashboard presents data under headings "Real-time macro analysis" and "Live AI Alerts", but the data is actually:

1. **13 Macro Assets** (USD/IDR, GOLD, OIL, COAL, NICKEL, CPO, BTC, S&P 500, NASDAQ, DOW, HANG SENG, NIKKEI, SHANGHAI): **Completely hardcoded** in source code, never fetched from API, frozen to old values
2. **"Live AI Alerts"**: Always includes 4 fake fallback alerts (BBCA volume spike, BMRI foreign flow, AMMN golden cross, UNVR RSI oversold) regardless of actual conditions, with timestamps calculated to look "fresh" (1-6 hours ago)

**The Impact**:
- User sees "Live AI Alerts" with timestamps "2 hours ago" every time they reload the page (data is stale/fake)
- User may think they're seeing real-time macro indicators when they're 6+ months old
- Breakout scanner & technical analysis ARE correctly calculated (no issue there)
- User trust damaged if they make trading decisions based on fake data

**Example Deception**:
```
"Live AI Alerts" (Headlines):
├─ BBCA: Volume Spike Alert (6 hours ago) ← FAKE, same every page reload
├─ BMRI: Foreign Flow (5 hours ago) ← FAKE, same alert always
├─ AMMN: Golden Cross (4 hours ago) ← FAKE, hardcoded
└─ UNVR: RSI Oversold (3 hours ago) ← FAKE, injected without condition

(User doesn't know these 4 are static fallbacks, thinks they're real-time)
```

**Data Accuracy Issue**:
```
Macro Dashboard (as of 2026-09-19):
- USD/IDR: 16,500 (hardcoded, actual is ~16,250)
- Gold: $1,950/oz (hardcoded, actual is ~$2,650)
- Oil: $85/bbl (hardcoded, actual is ~$98)
- Bitcoin: $45,000 (hardcoded, actual is ~$108,000)
```

**Solution Scope**:
Fix both bugs via two independent approaches:

### Bug #1: Static Macro Assets
**Option A (RECOMMENDED)**: Fetch live data for top 10 liquid symbols via yfinance, keep 3 non-public commodities (COAL, NICKEL, CPO) with transparent labeling as "Acuan Pasar (Estimasi)"

**Option B**: Keep hardcoded data but label as "Data Ilustratif" / "Tidak Real-time"

### Bug #2: Fallback Alerts Injection
**Option A (RECOMMENDED)**: Remove fallback alerts entirely, return empty state if no real alerts ("Tidak ada alert teknikal saat ini"), with only ACTUAL dynamic alerts from scanner

**Option B**: Keep fallback alerts but label them as "Alert Acuan" and only show them when no real alerts exist

---

## Detailed Problem Analysis

### Bug #1: Hardcoded Macro Assets

**Location**: `modules/market_intelligence.py`, lines ~471-486 (macro_assets array)

```python
macro_assets = [
    {"symbol": "USD", "price": 16500, "name": "USD/IDR", ...},      # FAKE
    {"symbol": "GOLD", "price": 1950, "name": "Gold", ...},         # FAKE
    {"symbol": "OIL", "price": 85, "name": "Oil", ...},            # FAKE
    # ... 10 more hardcoded values
]
```

**Current Data**: Frozen since code was written (estimated 6+ months old)

**Impact**:
- Market dashboard subtitle says "Real-time macro analysis" but data is frozen
- User sees outdated commodity prices
- No refresh mechanism exists (no API calls for these assets)

**Evidence**:
```bash
# Grep for hardcoded assets
$ grep -n "USD.*16500\|GOLD.*1950\|OIL.*85" modules/market_intelligence.py
# Result: Found (confirms hardcoding)

# Check for any fetch mechanism
$ grep -n "yfinance\|fetch.*macro\|API.*USD\|API.*GOLD" modules/market_intelligence.py
# Result: Not found (confirms no fetch mechanism)
```

---

### Bug #2: Fake Fallback Alerts

**Location**: `modules/market_intelligence.py`, function `generate_ai_alerts()` or similar

**Current Behavior**:
```python
fallback_alerts = [
    {"ticker": "BBCA", "signal": "Volume Spike", "timestamp": time_ago(6)},
    {"ticker": "BMRI", "signal": "Foreign Flow", "timestamp": time_ago(5)},
    {"ticker": "AMMN", "signal": "Golden Cross", "timestamp": time_ago(4)},
    {"ticker": "UNVR", "signal": "RSI Oversold", "timestamp": time_ago(3)},
]

# ALWAYS included (no condition check)
alerts = dynamic_alerts + fallback_alerts
```

**Problems**:
- Fallback alerts included unconditionally (even when dynamic alerts exist)
- Timestamp calculated fresh each page load to look "recent"
- User can't distinguish fake from real alerts
- Priority=95/90/85/80 makes fallbacks loiter at top of list

**Evidence**:
```bash
# Check alert generation
$ grep -A 20 "def generate_ai_alerts\|fallback_alerts" modules/market_intelligence.py
# Will show: fallback_alerts always appended, no `if not dynamic_alerts` check
```

---

## Implementation: Bug #1 (Macro Assets) — Option A

### Recommended Approach: Mix Live + Transparent Labels

**Fetch 10 Liquid Symbols via yfinance**:
- USD/IDR (via yfinance or Frankfurter API)
- Gold, Oil, WTI Crude (via yfinance as GC=F, CL=F, etc.)
- Bitcoin (via yfinance as BTC-USD)
- S&P 500, NASDAQ, Dow Jones (via yfinance: ^GSPC, ^IXIC, ^DJI)

**Keep 3 Non-Public Commodities with Transparency**:
- COAL, NICKEL, CPO: Label as `"source": "Data Acuan (Estimasi)"` + disclaimer
- Use industry averages or seeded baseline (not fresh fetch, OK to be slower-updating)

**Implementation Detail**:
```python
def fetch_macro_assets_data():
    macro_df = None
    
    # Try to fetch live data (may fail if yfinance blocked)
    try:
        macro_df = fetch_macro_assets_with_retry()  # NEW: W-V28 retry logic
    except:
        macro_df = None
    
    # Build response with transparency
    result = []
    
    # Live symbols (yfinance)
    live_symbols = ["USDX", "GC=F", "CL=F", "BTC-USD", "^GSPC", ...]
    for symbol in live_symbols:
        if macro_df is not None:
            price = macro_df[macro_df['symbol']==symbol]['price'].iloc[0]
            is_live = True
        else:
            price = FALLBACK_PRICES[symbol]  # Use old values
            is_live = False
        
        result.append({
            "symbol": symbol,
            "price": price,
            "is_live": is_live,
            "source": "Yahoo Finance (Live)" if is_live else "Data Acuan (Offline)",
            "data_age_seconds": calculate_age(...) if is_live else None,
        })
    
    # Non-public commodities (Estimasi, not live)
    for symbol in ["COAL", "NICKEL", "CPO"]:
        result.append({
            "symbol": symbol,
            "price": INDUSTRY_AVERAGE[symbol],
            "is_live": False,
            "source": "Acuan Pasar (Estimasi)",  # Transparent label
            "data_age_seconds": None,
        })
    
    return result
```

**Subtitle Adjustment**:
```
# Change from:
"Real-time macro analysis"

# To:
"Macro Indicators (Live data ketika tersedia, estimasi sebaliknya)"
```

---

## Implementation: Bug #2 (Fallback Alerts) — Option A

### Recommended Approach: Fallback Only When Empty

**Principle**: Use fallback alerts ONLY as last resort when no real alerts exist, NOT as top-of-list injection

```python
def generate_ai_alerts():
    # Generate REAL technical alerts from scanner
    dynamic_alerts = scan_for_technical_alerts()  # Actual RSI, volume, crossovers
    
    # Use fallback ONLY if no real alerts
    if not dynamic_alerts or len(dynamic_alerts) == 0:
        # Return empty state instead of fake alerts
        return {
            "alerts": [],
            "status": "EMPTY",
            "message": "Tidak ada alert teknikal saat ini. Scanner siap untuk kesempatan.",
        }
    
    # Return real alerts only (no fallback injection)
    return {
        "alerts": dynamic_alerts,
        "status": "SUCCESS",
    }
```

**Frontend Adjustment**:
- If `status == "EMPTY"`: Show empty state UI ("Tidak ada alert saat ini") instead of fakes
- If `status == "SUCCESS"`: Show real alerts

**This approach**:
- ✅ Eliminates fake data injection
- ✅ Gives user honest feedback (no alerts = no alerts, not masked by fakes)
- ✅ Real alerts stay 100% real when they exist

---

## Step-by-Step Execution

### Phase 1: Code Inspection (15 min)

**In `modules/market_intelligence.py`**:
1. Find `macro_assets` array (line ~471-486)
   - Verify it's hardcoded (literal values, no API calls)
   - Check if it's the ONLY source of macro data
2. Find `generate_ai_alerts()` or similar function
   - Verify `fallback_alerts` is unconditionally appended
   - Check alert timestamp calculation logic
3. Check existing `fetch_macro_assets_with_retry()` from W-V28
   - Verify it returns DataFrame with price/symbol columns
   - Understand error handling pattern

### Phase 2: Implement Bug #1 Fix (120 min)

**Step 2a: Prepare yfinance symbols mapping**
```python
LIVE_SYMBOLS = {
    "USD/IDR": "USDX=F",  # or use Frankfurter API alternative
    "Gold": "GC=F",
    "Oil": "CL=F",
    "Bitcoin": "BTC-USD",
    "S&P 500": "^GSPC",
    "NASDAQ": "^IXIC",
    "Dow Jones": "^DJI",
    "Hang Seng": "0001.HK",
    "Nikkei 225": "^N225",
    "Shanghai": "000001.SS",
}

ESTIMASI_SYMBOLS = {
    "Coal": 150.00,  # Use industry average, not real-time
    "Nickel": 8500.00,
    "CPO": 3800.00,
}
```

**Step 2b: Modify fetch function**
- Use existing `fetch_macro_assets_with_retry()` from W-V28 to get live data
- Fall back to old values if fetch fails
- Add `is_live`, `source`, `data_age_seconds` fields to response

**Step 2c: Update subtitle**
- Change `/templates/market_intelligence.html` or JS rendering function
- Old: "Real-time macro analysis"
- New: "Macro Indicators (Real-time ketika tersedia)"

### Phase 3: Implement Bug #2 Fix (60 min)

**Step 3a: Find fallback_alerts**
- Locate the definition and appending logic
- Document current priority scores

**Step 3b: Modify logic to conditional-only**
```python
if not dynamic_alerts or len(dynamic_alerts) < 1:
    # Return empty state
    return {"alerts": [], "status": "EMPTY"}
else:
    # Return real alerts only
    return {"alerts": dynamic_alerts, "status": "SUCCESS"}
```

**Step 3c: Update frontend empty state**
- If `status == "EMPTY"`, show UI message: "Tidak ada alert teknikal saat ini"
- Remove old "fallback alerts are shown" logic

### Phase 4: Verification (30 min)

**Syntax check**:
```bash
python -m py_compile modules/market_intelligence.py
```

**Unit tests**:
```bash
pytest tests/test_wv26_market_intelligence.py -v
# Verify:
# - Macro assets include is_live, source fields
# - Fallback alerts NOT appended when dynamic_alerts exist
# - Empty state returned correctly
```

**Full test suite**:
```bash
pytest tests/ -v
# All tests should pass (no regressions)
```

**Track A check**:
```bash
git diff HEAD~1 HEAD -- modules/scoring.py modules/risk.py modules/recommendation.py modules/market_regime.py
# Should show: ZERO lines changed
```

### Phase 5: Git Commit

```
fix(market-intelligence): resolve fake/static data in macro dashboard and alerts (W-V26)

- Fetch live data for 10 liquid macro symbols via yfinance (USD/IDR, Gold, Oil, BTC, indices)
- Add transparency: is_live, source, data_age_seconds fields for each asset
- Label non-public commodities (Coal, Nickel, CPO) as "Acuan Pasar (Estimasi)"
- Update subtitle: "Real-time macro analysis" → "Macro Indicators (Real-time ketika tersedia)"
- Fix fake alerts: Fallback alerts only shown when NO real alerts exist
- Empty state feedback: "Tidak ada alert teknikal saat ini" instead of injecting fakes
- All macro assets validated via yfinance/Frankfurter; fallback values used if offline
- Track A modules untouched (git diff confirmed)
```

---

## Success Criteria

✅ **Bug #1 Fixed: Macro Assets Transparency**
- 10 liquid symbols fetched via yfinance (or fallback if offline)
- Response includes `is_live`, `source`, `data_age_seconds` fields
- 3 non-public commodities labeled "Acuan Pasar (Estimasi)"
- Subtitle updated to reflect "real-time when available"
- No hardcoded old values visible to user

✅ **Bug #2 Fixed: Fallback Alerts Conditional**
- Fallback alerts ONLY shown when `dynamic_alerts` is empty
- No fake alerts mixed into real alerts
- Empty state UI shows honest message ("Tidak ada alert saat ini")
- Status field indicates EMPTY or SUCCESS

✅ **No Breaking Changes**
- Breakout scanner & technical analysis unaffected (already correct)
- All other market intelligence features work as before
- Portfolio, Advisor, Risk pages unaffected

✅ **All Tests Pass**
- `pytest tests/ -v` shows all passing (or same failures as before)
- No new regressions

✅ **Track A Protected**
- `git diff` shows 0 lines changed in scoring/risk/recommendation/market_regime

---

## Testing Approach

### Unit Tests (Required)
```python
# tests/test_wv26_market_intelligence.py

def test_macro_assets_have_transparency_fields():
    """Macro assets should include is_live, source, data_age_seconds"""
    assets = fetch_macro_assets_data()
    for asset in assets:
        assert "is_live" in asset
        assert "source" in asset
        # data_age_seconds may be None for estimasi
        assert "data_age_seconds" in asset

def test_fallback_alerts_not_injected_when_dynamic_exist():
    """Fallback alerts should NOT be appended when real alerts exist"""
    alerts = generate_ai_alerts()
    # If real alerts exist, no fallback should appear
    if alerts["status"] == "SUCCESS":
        for alert in alerts["alerts"]:
            assert alert["signal"] != "Volume Spike"  # Fake
            assert alert["signal"] != "Foreign Flow"  # Fake
            assert alert["signal"] != "Golden Cross"  # Fake
            assert alert["signal"] != "RSI Oversold"  # Fake

def test_empty_state_when_no_alerts():
    """If no real alerts, return empty state (not fake alerts)"""
    # Mock scanner to return no alerts
    alerts = generate_ai_alerts(scanner_result=[])
    assert alerts["status"] == "EMPTY"
    assert len(alerts["alerts"]) == 0
    assert "Tidak ada alert" in alerts.get("message", "")
```

### Integration Test (Optional)
Start server, verify via API:
```bash
# Check macro assets transparency
curl http://localhost:5000/api/market-intelligence | jq '.macro_assets[0]'
# Should show: is_live, source, data_age_seconds fields

# Check empty state when no real alerts
curl http://localhost:5000/api/market-intelligence | jq '.alerts'
# Should show: status="EMPTY" (not fake alerts if scanner returns nothing)
```

---

## Common Pitfalls to Avoid

❌ **Don't keep fallback alerts as default**
- Remove `fallback_alerts + dynamic_alerts`
- Replace with conditional logic: only fallback if dynamic is empty

❌ **Don't hardcode new values as replacement**
- Must actually fetch via yfinance (or use hybrid fallback)
- Hardcoding "new fake values" doesn't fix the bug

❌ **Don't break the breakout scanner**
- Technical alerts (volume, RSI, crossovers) are ALREADY correct
- Only fix macro assets fetch and fallback alerts logic
- Don't touch scanner_alerts or technical_analysis code

❌ **Don't change UI without warning**
- If switching from "always shows 4 alerts" to "sometimes empty", inform via empty state UI
- Design the empty state to be clear and helpful

---

## Coordination Notes

**Relationship to W-V28**:
- W-V28 created `fetch_macro_assets_with_retry()` function with exponential backoff
- W-V26 should **REUSE this function** (don't duplicate retry logic)
- Chain W-V28's retry function into W-V26's macro fetch

**Relationship to W-V27**:
- W-V26 and W-V27 are independent
- Can be worked on in parallel

---

## Questions for Team IDEA?

Before starting:
1. **yfinance availability**: Is yfinance accessible from production? If not, what's the fallback strategy?
   - Recommendation: Use Frankfurter API (free, no auth) for USD/IDR, yfinance for rest
2. **Empty state design**: How should empty alert state be displayed to user?
   - Recommendation: Gray card with message "Tidak ada alert teknikal saat ini. Scanner siap untuk kesempatan."
3. **Data age threshold**: When should data be considered "too old"? (e.g., >1 hour old → show warning?)
   - Recommendation: No hard threshold; always show `data_age_seconds` and let UI color-code if desired

---

## Checklist for Completion

- [ ] Inspect `modules/market_intelligence.py` for hardcoded macro_assets
- [ ] Inspect fallback_alerts logic (verify unconditional appending)
- [ ] Review W-V28 `fetch_macro_assets_with_retry()` function
- [ ] Prepare yfinance symbol mapping (LIVE_SYMBOLS dict)
- [ ] Implement fetching with transparency fields (is_live, source, data_age_seconds)
- [ ] Implement fallback conditional logic (only when NO real alerts)
- [ ] Update subtitle in template/JS
- [ ] Update UI empty state message
- [ ] Write unit tests for transparency, fallback logic, empty state
- [ ] Run syntax check: `python -m py_compile modules/market_intelligence.py`
- [ ] Run full test suite: `pytest tests/ -v`
- [ ] Verify Track A untouched: `git diff -- modules/scoring.py modules/risk.py modules/recommendation.py modules/market_regime.py`
- [ ] Create commit with message
- [ ] Push to remote
- [ ] Response document with raw git output

---

**Status**: Ready for Team IDEA  
**Assigned**: After W-V28/29/30 PM verification (can parallel with W-V27)  
**Contact PM if**: Ambiguity on yfinance/Frankfurter availability or empty state UI design
