def calculate_final_score(value_score, technical_score, risk_score, max_score_used=100):
    # =====================================
    # WEIGHTING MODEL (Filosofi Anda)
    # =====================================
    value_weight = 0.50
    technical_weight = 0.30
    risk_weight = 0.20

    raw_final = (
        (value_score * value_weight)
        +
        (technical_score * technical_weight)
        +
        (risk_score * risk_weight)
    )
    
    final_score = round(raw_final)

    # =====================================
    # CIRCUIT BREAKER LOGIC (Rem Darurat)
    # =====================================
    # Jika manajemen risiko sangat buruk (Risk Score = 40 / AVOID karena RR Ratio < 1),
    # Berikan penalti batas atas pada final score agar tidak memicu status "BUY/ACCUMULATE" secara tidak sengaja.
    if risk_score <= 40:
        # Batasi final score maksimal di angka 55 (Otomatis masuk kategori HOLD/WAIT)
        final_score = min(final_score, 55)
        
    # =====================================
    # DYNAMIC CONFIDENCE CALCULATION
    # =====================================
    # Confidence dihitung dari seberapa lengkap data fundamental yang berhasil di-extract (max_score_used)
    # Jika max_score_used dari fundamental murni 100, confidence = 100% dari final_score.
    if max_score_used < 100:
        confidence = round(final_score * (max_score_used / 100))
    else:
        confidence = final_score

    return {
        "final_score": final_score,
        "confidence": confidence
    }