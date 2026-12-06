def generate_recommendation(
    final_score,
    technical_score,
    rr_ratio,
    trend,
    market_regime,
    daily_turnover_avg=None,
    daily_volume_avg=None,
    market_score=None,
    data_completeness=None,
    eps=None
):
    # =====================================
    # PROTECTION LAYER (MUTLAK)
    # =====================================
    # W-V37: Block all recommendations for negative EPS (loss-making companies)
    if eps is not None and eps < 0:
        return "AVOID"

    # W-V36: Hard gate for minimal data completeness (<50%)
    if data_completeness is not None and data_completeness < 0.50:
        return "RESEARCH_ONLY"

    if rr_ratio < 1:
        return "AVOID"

    # =====================================
    # MARKET PENALTY LAYER (V8.2: Market Score is already in Final Score)
    # =====================================
    # Since V8.2 incorporates Market Score (15%) directly into Final Score,
    # we use final_score directly as adjusted_score to prevent double-counting.
    adjusted_score = final_score

    # =====================================
    # LOGIKA REKOMENDASI BASE
    # =====================================
    rec = "WAIT"
    
    # Skenario 1: Saham sedang BEARISH (Downtrend)
    if trend == "BEARISH":
        if technical_score < 10: 
            rec = "WAIT"
        elif adjusted_score >= 75: 
            rec = "ACCUMULATE"
        elif adjusted_score >= 60: 
            rec = "HOLD"
        else: 
            rec = "WAIT"

    # Skenario 2: Saham sedang RECOVERY (Mulai Reversal)
    elif trend == "RECOVERY":
        if adjusted_score >= 80: 
            rec = "ACCUMULATE"  # Maks ACCUMULATE di Recovery (belum konfirmasi breakout EMA50)
        elif adjusted_score >= 65: 
            rec = "ACCUMULATE"
        elif adjusted_score >= 50: 
            rec = "HOLD"
        else: 
            rec = "WAIT"

    # Skenario 3: Saham sedang SIDEWAYS (Konsolidasi)
    elif trend == "SIDEWAYS":
        if adjusted_score >= 80:
            rec = "ACCUMULATE"
        elif adjusted_score >= 60:
            rec = "HOLD"
        else:
            rec = "WAIT"

    # Skenario 4: Saham sedang BULLISH (Uptrend Nyata)
    else:
        if technical_score < 20: 
            rec = "WAIT"
        elif adjusted_score >= 85: 
            rec = "STRONG BUY"
        elif adjusted_score >= 75: 
            rec = "BUY"
        elif adjusted_score >= 65: 
            rec = "ACCUMULATE"
        elif adjusted_score >= 55: 
            rec = "HOLD"
        else: 
            rec = "WAIT"

    # =====================================
    # LIQUIDITY CHECK OVERRIDE (Quick Win #1)
    # =====================================
    is_low_liquidity = False
    if daily_turnover_avg is not None and daily_turnover_avg > 0:
        if daily_turnover_avg < 500_000_000:  # Rata-rata transaksi < Rp 500 Juta/hari
            is_low_liquidity = True
    elif daily_volume_avg is not None and daily_volume_avg > 0:
        if daily_volume_avg < 1_000_000:  # Rata-rata volume < 1 juta lembar
            is_low_liquidity = True

    if is_low_liquidity and rec in ("STRONG BUY", "BUY", "ACCUMULATE"):
        rec = "HOLD"

    # W-V36: Cap recommendations for partial data completeness (50% - 75%)
    if data_completeness is not None and data_completeness < 0.75:
        if rec in ("STRONG BUY", "BUY"):
            rec = "HOLD"

    return rec