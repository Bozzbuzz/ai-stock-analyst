def calculate_fundamental(info):
    per = info.get("trailingPE")
    pbv = info.get("priceToBook")
    roe = info.get("returnOnEquity")
    debt = info.get("debtToEquity")
    dividend = info.get("dividendYield")
    industry = info.get("industry", "")

    # ==========================
    # Dividend Normalization
    # ==========================
    if dividend is not None:
        dividend_pct = dividend if dividend > 1 else dividend * 100
    else:
        dividend_pct = None

    # ==========================
    # Scores Initialization
    # ==========================
    per_score = 0
    pbv_score = 0
    roe_score = 0
    debt_score = 0
    dividend_score = 0
    max_score = 0

    # PER (Proteksi Angka Negatif/Rugi)
    if per is not None:
        max_score += 20
        if 0 < per < 8:
            per_score = 20
        elif 0 < per < 12:
            per_score = 15
        elif 0 < per < 18:
            per_score = 10
        # Jika PER <= 0 artinya perusahaan merugi, score tetap 0

    # PBV (Proteksi Angka Negatif)
    if pbv is not None:
        max_score += 20
        if 0 < pbv < 1:
            pbv_score = 20
        elif 0 < pbv < 2:
            pbv_score = 15
        elif 0 < pbv < 3:
            pbv_score = 10

    # ROE (Hanya profit yang mendapat skor)
    if roe is not None:
        max_score += 25
        roe_pct = roe * 100
        if roe_pct > 20:
            roe_score = 25
        elif roe_pct > 15:
            roe_score = 20
        elif roe_pct > 10:
            roe_score = 15

    # Debt to Equity (Aman untuk Perbankan)
    if debt is not None:
        # Jika sektornya perbankan, rasio DER biasanya tidak relevan dengan standar industri biasa
        if "Bank" in industry:
            max_score += 15
            if debt < 400:     # Threshold disesuaikan khusus bank
                debt_score = 15
            elif debt < 600:
                debt_score = 10
        else:
            # Sektor Non-Bank (Normal)
            max_score += 15
            if 0 <= debt < 50:
                debt_score = 15
            elif 0 <= debt < 100:
                debt_score = 10

    # Dividend
    if dividend_pct is not None:
        max_score += 20
        if dividend_pct > 8:
            dividend_score = 20
        elif dividend_pct > 5:
            dividend_score = 15
        elif dividend_pct > 3:
            dividend_score = 10

    # Total Calculation
    raw_score = per_score + pbv_score + roe_score + debt_score + dividend_score

    if max_score > 0:
        value_score = round((raw_score / max_score) * 100)
    else:
        value_score = 0

    return {
        "per": per,
        "pbv": pbv,
        "roe": roe,
        "debt": debt,
        "dividend_pct": dividend_pct,
        "per_score": per_score,
        "pbv_score": pbv_score,
        "roe_score": roe_score,
        "debt_score": debt_score,
        "dividend_score": dividend_score,
        "value_score": value_score
    }