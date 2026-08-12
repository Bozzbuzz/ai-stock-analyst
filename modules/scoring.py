from providers import ScoreResult

def calculate_final_score(
    value_score,
    technical_score,
    risk_score,
    market_score=50.0,
    growth_score=0.0,
    sentiment_score=50.0,
    max_score_used=100,
    data_completeness=None,
    valuation_bonus=0.0
):
    # =====================================
    # WEIGHTING MODEL V8.2 (Value 40%, Technical 25%, Risk 20%, Market 15%)
    # =====================================
    value_weight = 0.40
    technical_weight = 0.25
    risk_weight = 0.20
    market_weight = 0.15

    raw_final = (
        (value_score * value_weight)
        + (technical_score * technical_weight)
        + (risk_score * risk_weight)
        + (market_score * market_weight)
    )
    
    final_score = round(raw_final)
    capped = False

    # =====================================
    # CIRCUIT BREAKER LOGIC (Rem Darurat)
    # =====================================
    if risk_score <= 40:
        final_score = min(final_score, 55)
        capped = True
        
    # =====================================
    # IMPROVED CONFIDENCE CALCULATION
    # =====================================
    if data_completeness is not None:
        confidence = round(final_score * max(0.2, min(1.0, data_completeness)))
    elif max_score_used < 100:
        confidence = round(final_score * (max_score_used / 100))
    else:
        confidence = final_score

    # Apply valuation bonus
    final_score_with_bonus = min(final_score + valuation_bonus, 100)
    
    # Cap final score with bonus also if circuit breaker triggered
    if capped:
        final_score_with_bonus = min(final_score_with_bonus, 55)

    return ScoreResult(
        base_score=final_score,
        valuation_bonus=valuation_bonus,
        final_score=final_score_with_bonus,
        confidence=f"{confidence}%",
        capped_by_circuit_breaker=capped
    )