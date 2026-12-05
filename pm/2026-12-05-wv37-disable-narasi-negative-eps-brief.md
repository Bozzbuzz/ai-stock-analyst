# W-V37: Disable Narasi for Negative EPS
## Prevent Accumulate Label for Loss-Making Stocks

**Task ID**: W-V37  
**Priority**: 🔴 KRITIS (Prevents dangerous recommendations)  
**Effort**: 1 week, 20-30 hours  
**Owner**: Team IDEA (Dev 1)  
**Blocker**: None (can run parallel with W-V35, W-V36)

---

## **Executive Summary**

**Problem**: Stock losing money still gets "ACCUMULATE" / "Fair value" labels
- Valuation module correctly flags: "Tidak dapat divaluasi (rugi)"
- But AI narasi still generates: "ACCUMULATE", "Fair value approach", "margin of safety"
- Contradiction: Can't value something that's losing money!

**Example**:
```
Stock with EPS = -2000 (losing money):
- Valuation verdict: "Tidak dapat divaluasi (rugi)" ← Correct
- AI Narasi: "Recommend ACCUMULATE. Fair value approach..." ← ❌ WRONG!
- Contradiction makes investor confused
```

**Solution**: Override ALL narasi to AVOID + waiting message when EPS < 0

**Result**:
```
Stock with EPS = -2000:
- Recommendation: AVOID
- Narasi: "Wait for profitability before consideration"
- Clear, safe, consistent ✅
```

---

## **Detailed Scope**

### **1. Problem Analysis**

**Current Flow**:
```
Valuation Module:
  if eps < 0:
      status = "Tidak dapat divaluasi (rugi)" ← Correct!
  
AI Narasi Module:
  recommendation = analyze_valuation(...)  # Ignores "rugi" flag
  if recommendation == "FAIR":
      narasi = "Stock mendekati fair value. Accumulate..."  ← ❌ Wrong!
```

**Why it happens**:
- Valuation correctly returns "rugi" status
- But narasi module doesn't check this status before generating text
- Narasi only looks at: fair_value vs current price
- If fair_value is "N/A" or null, narasi still generates content

---

### **2. Files to Modify**

#### **File 1: `modules/recommendation.py`**

**Find**: Main `generate_recommendation()` function

**Current logic**:
```python
def generate_recommendation(fundamental, technical, risk, fair_value):
    # Analyze each component
    value_recommendation = analyze_fundamental(fundamental)  # Can be ACCUMULATE
    tech_recommendation = analyze_technical(technical)
    risk_recommendation = analyze_risk(risk)
    
    # Merge into final recommendation
    # ... logic to combine scores ...
    
    return recommendation
```

**Add check for negative EPS at START**:
```python
def generate_recommendation(fundamental, technical, risk, fair_value):
    """Generate trading recommendation with EPS safeguard"""
    
    # SAFETY GATE: Block all recommendations for negative EPS
    if fundamental.earnings is not None and fundamental.earnings < 0:
        return {
            'recommendation': 'AVOID',
            'action': 'Tunggu hingga profitable',
            'narasi': 'Perusahaan belum menguntungkan. Earnings negatif menunjukkan '
                     'kerugian operasional. Tunggu hingga perusahaan kembali profitable '
                     'sebelum pertimbangkan valuasi dan akumulasi.',
            'valuation_status': 'Tidak dapat divaluasi - Perusahaan rugi',
            'confidence': 100,  # High confidence in AVOID for losing companies
            'technical_view': technical,
            'risk_level': risk.risk_score
        }
    
    # Rest of normal recommendation logic below
    value_recommendation = analyze_fundamental(fundamental)
    # ... etc
```

---

#### **File 2: `modules/ai_explanation.py`**

**Find**: Function that generates narasi text (like `generate_explanation()`)

**Add same check**:
```python
def generate_explanation(fundamental, technical, risk, fair_value, recommendation):
    """Generate AI explanation with EPS safeguard"""
    
    # SAFETY GATE: No valuasi narasi for negative EPS
    if fundamental.earnings is not None and fundamental.earnings < 0:
        explanation = {
            'section_1_overview': f"Saham {ticker} sedang mengalami kerugian operasional dengan "
                                 f"EPS negatif {fundamental.earnings:.0f}.",
            'section_2_valuation': "Analisis valuasi tidak dapat dilakukan karena perusahaan belum profitable.",
            'section_3_technical': f"Technical: {technical_summary}",
            'section_4_risk': f"Risk level: {risk_summary}",
            'section_5_decision': "TUNGGU. Pantau hingga perusahaan kembali profitable.",
            'ai_summary': "Tidak ada basis valuasi untuk stocks yang rugi. Tunggu sinyal profitabilitas."
        }
        return explanation
    
    # Normal explanation flow for profitable companies
    # ... existing code ...
```

---

### **3. Key Changes Summary**

**Location**: Top of recommendation generation functions

**Check implemented**:
```python
if fundamental.earnings < 0:
    # Override everything
    return {
        'recommendation': 'AVOID',
        'narasi': 'Waiting for profitability',
        'confidence': 100  # Very sure about AVOID
    }
```

**Prevents**:
- ❌ ACCUMULATE label for negative EPS
- ❌ "Fair value approach" for losing companies
- ❌ "Margin of safety" for unvaluable stocks
- ❌ Any bullish narasi when EPS < 0

**Allows**:
- ✅ Technical view (can still see uptrend even if unprofitable)
- ✅ Risk level (still show volatility info)
- ✅ Support/resistance (still useful for trading)
- ✅ But NO valuasi/fundamental recommendation

---

### **4. Testing Strategy**

#### **Test 1: Negative EPS Blocking**

```python
def test_negative_eps_blocks_all_valuasi():
    """Verify no ACCUMULATE/FAIR for negative EPS"""
    
    # Stock with negative EPS
    fundamental = {
        'trailingPE': 0,  # Will be invalid
        'bookValue': 1000,
        'marketCap': 500,  # Lower than book = valuable
        'earnings': -2000,  # ← NEGATIVE
        'revenue': 100000,
    }
    
    recommendation = generate_recommendation(
        fundamental=fundamental,
        technical=mock_technical,
        risk=mock_risk,
        fair_value=mock_fair_value
    )
    
    # Must be AVOID, never ACCUMULATE
    assert recommendation['recommendation'] == 'AVOID'
    assert 'ACCUMULATE' not in recommendation['narasi']
    assert 'Fair' not in recommendation['narasi']
    assert 'profitable' in recommendation['narasi'].lower()
```

---

#### **Test 2: Positive EPS Still Works**

```python
def test_positive_eps_allows_normal_recommendation():
    """Verify normal flow for positive EPS"""
    
    fundamental = {
        'trailingPE': 10,
        'earnings': 5000,  # ← POSITIVE
        'revenue': 100000,
        'roe': 0.15
    }
    
    recommendation = generate_recommendation(...)
    
    # Can be anything except AVOID
    assert recommendation['recommendation'] in ['BUY', 'STRONG_BUY', 'HOLD', 'ACCUMULATE']
    assert 'profitable' not in recommendation['narasi']  # No waiting message
```

---

#### **Test 3: Real Example - EXCL Type Stock**

```python
def test_excl_like_negative_eps():
    """Test with EXCL-like loss-making stock"""
    
    # Simulate EXCL: good assets but losing money
    fundamental = {
        'ticker': 'EXCL.JK',
        'sector': 'Telecom',
        'marketCap': 50000,
        'bookValue': 60000,  # Over-valued by assets
        'earnings': -5000,  # ← Losing money
        'revenue': 30000,
    }
    
    # Even with attractive metrics:
    result = generate_recommendation(fundamental, ...)
    
    # Must be AVOID
    assert result['recommendation'] == 'AVOID'
    # Narasi must mention: waiting for profit, not for accumulating
    assert 'tunggu' in result['narasi'].lower()
    assert 'profitable' in result['narasi'].lower()
```

---

#### **Test 4: Edge Case - Zero EPS**

```python
def test_zero_eps_treatment():
    """Check if zero EPS also blocked"""
    
    fundamental = {
        'earnings': 0,  # Breakeven
        'revenue': 50000
    }
    
    result = generate_recommendation(fundamental, ...)
    
    # Zero is not strictly negative, but borderline
    # Should probably also be AVOID or at least NOT ACCUMULATE
    assert result['recommendation'] != 'ACCUMULATE'
    assert result['recommendation'] != 'STRONG_BUY'
```

---

### **5. Response Format**

**Before W-V37**:
```json
{
  "recommendation": "ACCUMULATE",
  "narasi": "Fair value approach. Margin of safety mendekati level optimal.",
  "valuation_status": "Tidak dapat divaluasi (rugi)",  // ← Contradiction!
  "confidence": 60
}
```

**After W-V37**:
```json
{
  "recommendation": "AVOID",
  "action": "Tunggu hingga profitable",
  "narasi": "Perusahaan belum menguntungkan. Earnings negatif menunjukkan kerugian operasional. Tunggu hingga perusahaan kembali profitable sebelum pertimbangkan valuasi dan akumulasi.",
  "valuation_status": "Tidak dapat divaluasi - Perusahaan rugi",
  "technical_view": {
    "trend": "Uptrend",
    "support": 450,
    "resistance": 550
    // Can still show technical, but no valuation buy signal
  },
  "confidence": 100  // Very confident in AVOID
}
```

---

### **6. Code Review Checklist**

- [ ] Negative EPS check at start of `generate_recommendation()`
- [ ] Negative EPS check at start of `generate_explanation()`
- [ ] Returns AVOID + waiting message (not ACCUMULATE)
- [ ] Narasi clearly explains why (earnings negative)
- [ ] Technical view still shown (not hidden)
- [ ] Risk still shown (not hidden)
- [ ] Zero EPS also handled (not just negative)
- [ ] All 4 test cases pass
- [ ] Full regression suite passes (228/228)
- [ ] No change to positive EPS flow
- [ ] Response backward compatible
- [ ] Track A unchanged (0 diff)

---

## **Acceptance Criteria**

✅ **All must be true**:

1. **Negative EPS Blocks All Valuasi**:
   - Recommendation: AVOID (not ACCUMULATE/FAIR)
   - Narasi mentions: loss, waiting for profit
   - No "margin of safety" text
   - No "fair value approach" text

2. **Explanation Consistent**:
   - `generate_recommendation()` returns AVOID
   - `generate_explanation()` explains why
   - Both messages aligned

3. **Technical/Risk Still Shown**:
   - Technical view in response (trend, support, resistance)
   - Risk level in response
   - Just NOT valuation-based recommendation

4. **Tests Pass**:
   - `test_negative_eps_blocks_all_valuasi()` ✅
   - `test_positive_eps_allows_normal_recommendation()` ✅
   - `test_excl_like_negative_eps()` ✅
   - `test_zero_eps_treatment()` ✅

5. **No Regressions**:
   - Full suite: 228/228 ✅
   - Positive EPS stocks unchanged
   - Response format backward compatible

6. **Code Quality**:
   - Track A: 0 diff
   - Clean, understandable code
   - Well-documented

---

## **Implementation Timeline**

**Day 1**: Understand current recommendation flow
**Day 2-3**: Add check in `generate_recommendation()`
**Day 4**: Add check in `generate_explanation()`
**Day 5**: Write tests
**Day 6**: Final validation & commit

---

## **Real-World Impact**

### **Case: EXCL Before W-V37**
```
PM Audit Finding: "EXCL still gets ACCUMULATE even with negative earnings"

Current output:
{
  "recommendation": "ACCUMULATE",  // ❌ Wrong
  "narasi": "Stock nearnya fair value. Accumulate di level ini.",  // ❌ Wrong
  "earnings": -2500,  // ← Losing money!
  "valuation": "N/A"
}
```

### **Case: EXCL After W-V37**
```
PM Audit Finding FIXED: "EXCL now correctly shows AVOID"

New output:
{
  "recommendation": "AVOID",  // ✅ Correct
  "narasi": "Perusahaan belum menguntungkan. Tunggu hingga profitable.",  // ✅ Clear
  "earnings": -2500,  // ← Losing money (not hidden)
  "valuation": "Tidak dapat divaluasi - Perusahaan rugi"  // ✅ Consistent
}
```

---

## **Notes for Team IDEA**

1. **This is about consistency**, not hiding information
2. Technical info still shown (uptrend, support/resistance)
3. Just no "BUY" recommendation when company is losing money
4. Very quick to implement (~20-30 hours)
5. High impact (prevents dangerous recommendation)

---

**Effort**: 1 week, 20-30 hours  
**Blocker**: None (can run parallel with W-V35, W-V36)  
**Type**: Safety improvement

Ready to implement? 🚀
