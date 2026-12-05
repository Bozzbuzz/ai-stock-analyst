# W-V36: Data Completeness as Hard Gate
## Prevent High Scores from Stocks with Minimal Data

**Task ID**: W-V36  
**Priority**: 🔴 KRITIS (Safety blocker)  
**Effort**: 1-2 weeks, 40-60 hours  
**Owner**: Team IDEA (Dev 1)  
**Blocker**: None (but recommended after W-V35)

---

## **Executive Summary**

**Problem**: Stock with only PER (25% data) can get Strong Buy score 90+
- Confidence reduced, but doesn't block recommendation
- Unsafe for real trading decisions

**Example**:
```
Stock with minimal data (only PER, no PB/ROE/Debt/FCF/Div):
- Data completeness: 25%
- Confidence: 50% (reduced)
- Recommendation: STRONG BUY ← ❌ WRONG!
```

**Solution**: Implement hard gates based on data completeness tiers:
- **100% data**: Can recommend BUY/STRONG_BUY
- **75% data**: Can recommend BUY/STRONG_BUY
- **50-75% data**: Only HOLD/ACCUMULATE
- **<50% data**: RESEARCH_ONLY (no actionable recommendation)

**Result**:
```
Stock with minimal data (25%):
- Data completeness: 25%
- Recommendation: RESEARCH_ONLY ← ✅ SAFE!
```

---

## **Detailed Scope**

### **1. Data Completeness Calculation**

**Required fields** (for 100% completeness):
```python
required_fields = {
    'trailingPE': 'Profitability',
    'forwardPE': 'Growth expectation',
    'priceToBook': 'Book value',
    'dividendYield': 'Income',
    'betaOrVola': 'Risk',
    'roe': 'Profitability',
    'debtToEquity': 'Leverage',
    'freeFlowCash': 'Cash generation',
    'currentRatio': 'Liquidity',
    'operatingMargin': 'Efficiency',
    'growth': 'Historical growth rate'
}
# Total: 11 fields for 100%
```

**Completeness calculation**:
```python
def calculate_data_completeness(fundamental_info):
    """Calculate percentage of available fundamental data"""
    
    required = 11  # Number of required fields
    available = 0
    missing_fields = []
    
    for field, description in required_fields.items():
        value = fundamental_info.get(field)
        if value is not None and value != 0:
            available += 1
        else:
            missing_fields.append(f"{field} ({description})")
    
    completeness = available / required  # 0.0 to 1.0
    
    return {
        'completeness_pct': completeness * 100,  # 0-100%
        'available_fields': available,
        'required_fields': required,
        'missing_fields': missing_fields,
        'tier': determine_tier(completeness)
    }

def determine_tier(completeness):
    """Determine data tier based on completeness"""
    if completeness >= 0.90:  # 10+ fields
        return 'COMPLETE'  # 100%
    elif completeness >= 0.75:  # 8-9 fields
        return 'SUBSTANTIAL'  # 75%
    elif completeness >= 0.50:  # 5-7 fields
        return 'PARTIAL'  # 50%
    else:  # <5 fields
        return 'MINIMAL'  # <50%
```

---

### **2. Gate Implementation**

**Location**: `modules/scoring.py` → `calculate_final_score()`

**Current code**:
```python
def calculate_final_score(...):
    # Calculates score
    final_score = ...
    return {
        'score': final_score,
        'confidence': ...,  # Can be low, but doesn't block
    }
```

**After W-V36**:
```python
def calculate_final_score(..., data_completeness_pct):
    # First: Check data completeness gate
    completeness = data_completeness_pct / 100.0  # Convert 0-100 to 0-1
    
    if completeness < 0.50:
        # Hard gate: insufficient data
        return {
            'recommendation': 'RESEARCH_ONLY',
            'score': None,
            'reason': f'Insufficient data ({completeness*100:.0f}%). Need at least 50% completeness for actionable recommendations.',
            'missing_data': [...],
            'data_completeness_pct': data_completeness_pct,
        }
    
    # Second: Calculate score (existing logic)
    final_score = (
        value_score * 0.35 +
        technical_score * 0.15 +
        risk_score * 0.25 +
        market_score * 0.20 +
        growth_score * 0.05
    )
    final_score += valuation_bonus
    
    # Third: Apply tier-based caps
    if completeness < 0.75:
        # Cap recommendations for partial data
        if final_score >= 70:  # Would be STRONG_BUY
            recommendation = 'BUY'  # Downgrade to BUY
        elif final_score >= 55:
            recommendation = 'HOLD'  # Downgrade to HOLD
        else:
            recommendation = 'ACCUMULATE'
    else:
        # Full recommendations for substantial/complete data
        if final_score >= 70:
            recommendation = 'STRONG_BUY'
        elif final_score >= 55:
            recommendation = 'BUY'
        # ... etc
    
    return {
        'recommendation': recommendation,
        'score': final_score,
        'data_completeness_pct': data_completeness_pct,
        'data_tier': determine_tier(completeness),
        'missing_fields': [...],
        'note': 'Based on limited data' if completeness < 0.75 else None,
    }
```

---

### **3. Files to Modify**

#### **File 1: `modules/fundamental.py`**

**Add function** at top level:
```python
def calculate_data_completeness(fundamental_info):
    """Calculate percentage of available fundamental data"""
    
    required_fields = {
        'trailingPE': 'P/E Ratio',
        'forwardPE': 'Forward P/E',
        'priceToBook': 'Price-to-Book',
        'dividendYield': 'Dividend Yield',
        'beta': 'Beta',
        'returnOnEquity': 'ROE',
        'debtToEquity': 'Debt/Equity',
        'freeCashFlow': 'Free Cash Flow',
        'currentRatio': 'Current Ratio',
        'operatingMargin': 'Operating Margin',
        'revenueGrowth': 'Revenue Growth'
    }
    
    available = 0
    missing = []
    
    for field in required_fields.keys():
        value = fundamental_info.get(field)
        # Check if field exists and is not None/0/empty
        if value is not None and str(value).strip() and float(value) != 0:
            available += 1
        else:
            missing.append(field)
    
    completeness = available / len(required_fields)
    
    return {
        'completeness_pct': round(completeness * 100, 1),
        'available': available,
        'required': len(required_fields),
        'missing_fields': missing,
        'tier': 'COMPLETE' if completeness >= 0.90 else
                'SUBSTANTIAL' if completeness >= 0.75 else
                'PARTIAL' if completeness >= 0.50 else
                'MINIMAL'
    }
```

**Modify `CalculateFundamental` class**:
```python
class FundamentalScores:
    def __init__(self, ...):
        # Existing code
        self.data_completeness = calculate_data_completeness(fundamental_info)
        self.completeness_pct = self.data_completeness['completeness_pct']
```

---

#### **File 2: `modules/scoring.py`**

**Add gate at start of `calculate_final_score()`**:
```python
def calculate_final_score(
    value_score, technical_score, risk_score, market_score,
    growth_score, sentiment_score,
    max_score_used, data_completeness, valuation_bonus
):
    """Calculate final score with data completeness gate"""
    
    # GATE 1: Check minimum data completeness
    if data_completeness < 0.50:  # < 50%
        return {
            'recommendation': 'RESEARCH_ONLY',
            'final_score': None,
            'reason': f'Insufficient data ({data_completeness*100:.0f}%). Please gather at least 50% of fundamental data.',
            'data_completeness': data_completeness,
            'confidence': 0,
        }
    
    # Calculate score (existing formula)
    weighted_sum = (
        value_score * 0.35 +
        technical_score * 0.15 +
        risk_score * 0.25 +
        market_score * 0.20 +
        growth_score * 0.05
    )
    
    final_score = weighted_sum + valuation_bonus
    final_score = max(0, min(100, final_score))  # Cap 0-100
    
    # GATE 2: Apply tier-based recommendation caps
    if data_completeness < 0.75:  # Partial data
        if final_score >= 70:
            recommendation = 'BUY'  # Was STRONG_BUY, downgrade
        elif final_score >= 55:
            recommendation = 'HOLD'  # Cap at HOLD
        else:
            recommendation = 'ACCUMULATE'
        
        data_note = 'Limited data available. Verify fundamentals before trading.'
    else:  # Substantial/Complete data
        if final_score >= 70:
            recommendation = 'STRONG_BUY'
        elif final_score >= 55:
            recommendation = 'BUY'
        # ... etc
        
        data_note = None
    
    return {
        'recommendation': recommendation,
        'final_score': round(final_score, 1),
        'value_score': value_score,
        'technical_score': technical_score,
        'risk_score': risk_score,
        'market_score': market_score,
        'growth_score': growth_score,
        'data_completeness': round(data_completeness * 100, 1),
        'data_note': data_note,
        'confidence': calculate_confidence(...)
    }
```

---

### **4. API Response Changes**

**Before W-V36**:
```json
{
  "recommendation": "STRONG_BUY",
  "final_score": 85,
  "confidence": 40  // ← Only indicator of low data
}
```

**After W-V36**:
```json
{
  "recommendation": "BUY",  // ← Downgraded due to incomplete data
  "final_score": 85,
  "data_completeness": 45,
  "data_tier": "MINIMAL",
  "missing_fields": ["ROE", "FCF", "Debt/Equity", "Div Yield", "Op Margin", "Growth"],
  "data_note": "Limited data available. Verify fundamentals before trading.",
  "confidence": 40
}
```

---

### **5. Testing Strategy**

#### **Test 1: Data Completeness Calculation**

```python
def test_data_completeness_calculation():
    """Test completeness percentage calculation"""
    
    # Stock with all 11 fields
    full_data = {
        'trailingPE': 15, 'forwardPE': 12, 'priceToBook': 2.0,
        'dividendYield': 0.03, 'beta': 1.0, 'returnOnEquity': 0.15,
        'debtToEquity': 0.5, 'freeCashFlow': 1000, 'currentRatio': 1.5,
        'operatingMargin': 0.20, 'revenueGrowth': 0.10
    }
    result = calculate_data_completeness(full_data)
    assert result['completeness_pct'] == 100.0
    assert result['tier'] == 'COMPLETE'
    
    # Stock with only PE (1/11 = 9%)
    minimal_data = {'trailingPE': 15}
    result = calculate_data_completeness(minimal_data)
    assert result['completeness_pct'] == 9.0
    assert result['tier'] == 'MINIMAL'
    assert len(result['missing_fields']) == 10
```

---

#### **Test 2: Hard Gate Enforcement**

```python
def test_hard_gate_minimal_data():
    """Verify RESEARCH_ONLY for <50% data"""
    
    # Score would be 85 normally, but blocked by gate
    result = calculate_final_score(
        value_score=90, technical_score=80, risk_score=70, market_score=75,
        growth_score=85, sentiment_score=0,
        max_score_used=100, data_completeness=0.30,  # 30%
        valuation_bonus=5
    )
    
    assert result['recommendation'] == 'RESEARCH_ONLY'
    assert result['final_score'] is None
    assert 'Insufficient data' in result['reason']

def test_tier_based_cap():
    """Verify recommendations capped for 50-75% data"""
    
    # Same scores, but with 60% data (PARTIAL tier)
    result = calculate_final_score(
        value_score=90, technical_score=80, risk_score=70, market_score=75,
        growth_score=85, sentiment_score=0,
        max_score_used=100, data_completeness=0.60,  # 60%
        valuation_bonus=5
    )
    
    assert result['recommendation'] != 'STRONG_BUY'  # Must be downgraded
    assert result['recommendation'] in ['BUY', 'HOLD']
    assert 'Limited data' in result['data_note']
```

---

#### **Test 3: Real Stock Examples**

```python
def test_minimal_data_stock():
    """Real example: stock with only PER"""
    
    # EXCL-like stock with only PER, no other data
    fundamental = {
        'trailingPE': 8,  # Only this field
        'sector': 'Energy'
    }
    
    completeness = calculate_data_completeness(fundamental)
    assert completeness['completeness_pct'] == 9.0  # 1/11
    assert 'MINIMAL' in completeness['tier']
    
    # Even with high value_score, should get RESEARCH_ONLY
    score_result = calculate_final_score(
        value_score=95,  # Looks attractive
        technical_score=70,
        risk_score=70,
        market_score=70,
        growth_score=0,
        sentiment_score=0,
        max_score_used=100,
        data_completeness=completeness['completeness_pct']/100,
        valuation_bonus=0
    )
    
    assert score_result['recommendation'] == 'RESEARCH_ONLY'
    assert 'PER' not in score_result['missing_fields']  # Has PER
    assert len(score_result['missing_fields']) == 10  # Missing 10 fields
```

---

### **6. Code Review Checklist**

- [ ] `calculate_data_completeness()` correctly counts available fields
- [ ] Gate blocks RESEARCH_ONLY for <50% data
- [ ] Recommendations capped for 50-75% data
- [ ] No recommendations change for ≥75% data (backward compatible)
- [ ] Response includes `data_completeness`, `data_tier`, `missing_fields`, `data_note`
- [ ] All 3 test cases pass (calculation, gate, real examples)
- [ ] Full regression test passes (228/228)
- [ ] Response backward compatible (old clients still work)
- [ ] Track A unchanged (0 diff)

---

## **Acceptance Criteria**

✅ **All must be true**:

1. **Gate Blocks Minimal Data**:
   - <50% completeness → RESEARCH_ONLY
   - Score becomes null
   - Reason provided

2. **Tier-Based Caps Work**:
   - 50-75% completeness → Max HOLD/BUY
   - ≥75% completeness → Full recommendations (unchanged)

3. **Data Info Included**:
   - Response includes completeness_pct
   - Lists missing_fields
   - Includes data_tier
   - Shows data_note when capped

4. **Tests Pass**:
   - `test_data_completeness_calculation()` ✅
   - `test_hard_gate_minimal_data()` ✅
   - `test_tier_based_cap()` ✅
   - `test_minimal_data_stock()` ✅

5. **No Regressions**:
   - Full suite: 228/228 ✅
   - Existing recommendations unchanged for good data
   - Response format backward compatible

6. **Code Quality**:
   - Track A: 0 diff
   - Clean implementation
   - Well-documented

---

## **Implementation Timeline**

**Day 1-2**: Understand current scoring & data handling
**Day 3-4**: Implement `calculate_data_completeness()`
**Day 5-6**: Implement gates in `calculate_final_score()`
**Day 7**: Write & pass tests
**Day 8**: Final validation & commit

---

## **Impact Examples**

### **Example 1: Stock with 25% Data**
```
Before W-V36:
- Data: Only PER
- Score: 85/100
- Rec: STRONG BUY ← ❌ Dangerous!
- Confidence: 50%

After W-V36:
- Data: Only PER (9%)
- Score: N/A
- Rec: RESEARCH_ONLY ← ✅ Safe!
- Note: "Need 50% data minimum"
```

### **Example 2: Stock with 70% Data**
```
Before W-V36:
- Data: PE, PB, ROE, FCF, Debt
- Score: 72/100
- Rec: STRONG_BUY ← Unsafe with partial data
- Confidence: 70%

After W-V36:
- Data: (5/11 fields)
- Score: 72/100
- Rec: BUY ← ✅ Downgraded!
- Note: "Limited data, verify before trading"
```

### **Example 3: Stock with 100% Data**
```
Before & After W-V36:
- Data: All 11 fields
- Score: 72/100
- Rec: STRONG_BUY ← Unchanged
- Confidence: 100%
```

---

**Effort**: 1-2 weeks, 40-60 hours  
**Blocker**: None (can run parallel with W-V35)  
**Type**: Safety improvement

Ready to implement? 🚀
