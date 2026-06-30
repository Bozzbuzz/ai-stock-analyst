def generate_recommendation(final_score, technical_score, rr_ratio, trend, market_regime):
    # =====================================
    # PROTECTION LAYER (MUTLAK)
    # =====================================
    if rr_ratio < 1:
        return "AVOID"

    # =====================================
    # MARKET PENALTY LAYER (Ide Brilian Anda)
    # =====================================
    market_penalty = 0

    if market_regime == "BEAR MARKET":
        market_penalty = 10
    elif market_regime == "SIDEWAYS / RECOVERY":
        market_penalty = 5

    # Skor yang sudah disesuaikan dengan "Cuaca Makro" IHSG
    adjusted_score = final_score - market_penalty

    # =====================================
    # LOGIKA REKOMENDASI (Menggunakan Adjusted Score)
    # =====================================
    
    # Skenario 1: Saham sedang BEARISH (Downtrend)
    if trend == "BEARISH":
        if technical_score < 10: 
            return "WAIT"
        if adjusted_score >= 75: 
            return "ACCUMULATE"
        elif adjusted_score >= 60: 
            return "HOLD"
        else: 
            return "WAIT"

    # Skenario 2: Saham sedang RECOVERY (Mulai Reversal)
    elif trend == "RECOVERY":
        if adjusted_score >= 80: 
            return "BUY"
        elif adjusted_score >= 65: 
            return "ACCUMULATE"
        elif adjusted_score >= 50: 
            return "HOLD"
        else: 
            return "WAIT"

    # Skenario 3: Saham sedang BULLISH (Uptrend Nyata)
    else:
        if technical_score < 20: 
            return "WAIT"
        if adjusted_score >= 85: 
            return "STRONG BUY"
        elif adjusted_score >= 75: 
            return "BUY"
        elif adjusted_score >= 65: 
            return "ACCUMULATE"
        elif adjusted_score >= 55: 
            return "HOLD"
        else: 
            return "WAIT"