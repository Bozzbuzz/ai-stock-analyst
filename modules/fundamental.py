from providers import FundamentalResult

def calculate_fundamental(info):
    per = info.get("trailingPE")
    pbv = info.get("priceToBook")
    roe = info.get("returnOnEquity")
    debt = info.get("debtToEquity")
    dividend = info.get("dividendYield")
    payout_ratio = info.get("payoutRatio")
    peg_ratio = info.get("pegRatio")
    industry = info.get("industry", "")
    sector = info.get("sector", "")

    # ==========================
    # Dividend Normalization
    # ==========================
    if dividend is not None:
        if dividend < 1.0:
            dividend_pct = round(dividend * 100, 2)
        else:
            dividend_pct = round(dividend, 2)
    else:
        dividend_pct = None

    # ==========================
    # Sector Normalization Profiles
    # ==========================
    # Adjust P/E, P/B and ROE bounds based on industry dynamics
    is_bank = "Bank" in industry or "Financial" in sector
    is_tech = "Tech" in industry or "Technology" in sector or "Software" in industry
    is_mining = "Mining" in industry or "Energy" in sector or "Oil" in industry
    is_consumer = "Consumer" in industry or "Defensive" in sector or "Food" in industry

    # Sector normalizations:
    # PE Limits: (pe_ideal, pe_good, pe_ok)
    # PB Limits: (pb_ideal, pb_good, pb_ok)
    # ROE Limits: (roe_ideal, roe_good, roe_ok)
    if is_bank:
        pe_ideal, pe_good, pe_ok = 8, 12, 15
        pb_ideal, pb_good, pb_ok = 1.0, 1.8, 2.8
        roe_ideal, roe_good, roe_ok = 15, 12, 8
    elif is_tech:
        pe_ideal, pe_good, pe_ok = 15, 25, 35
        pb_ideal, pb_good, pb_ok = 2.0, 3.5, 5.0
        roe_ideal, roe_good, roe_ok = 20, 15, 10
    elif is_mining:
        pe_ideal, pe_good, pe_ok = 6, 10, 14
        pb_ideal, pb_good, pb_ok = 1.0, 1.8, 2.5
        roe_ideal, roe_good, roe_ok = 18, 12, 8
    elif is_consumer:
        pe_ideal, pe_good, pe_ok = 12, 18, 24
        pb_ideal, pb_good, pb_ok = 1.5, 2.5, 3.5
        roe_ideal, roe_good, roe_ok = 15, 12, 8
    else: # Default profile
        pe_ideal, pe_good, pe_ok = 10, 15, 20
        pb_ideal, pb_good, pb_ok = 1.0, 2.0, 3.0
        roe_ideal, roe_good, roe_ok = 15, 12, 8

    # ==========================
    # Scores Initialization
    # ==========================
    per_score = 0
    pbv_score = 0
    roe_score = 0
    debt_score = 0
    dividend_score = 0
    max_score = 0

    # PER (Proteksi Angka Negatif/Rugi & Sector Normalized)
    if per is not None:
        max_score += 20
        if 0 < per < pe_ideal:
            per_score = 20
        elif 0 < per < pe_good:
            per_score = 15
        elif 0 < per < pe_ok:
            per_score = 10

    # PBV (Proteksi Angka Negatif & Sector Normalized)
    if pbv is not None:
        max_score += 20
        if 0 < pbv < pb_ideal:
            pbv_score = 20
        elif 0 < pbv < pb_good:
            pbv_score = 15
        elif 0 < pbv < pb_ok:
            pbv_score = 10

    # ROE (Hanya profit yang mendapat skor & Sector Normalized)
    if roe is not None:
        max_score += 25
        # Defensive unit guard (decimal vs percent)
        roe_pct = roe if abs(roe) > 1.0 else roe * 100
        if roe_pct > roe_ideal:
            roe_score = 25
        elif roe_pct > roe_good:
            roe_score = 20
        elif roe_pct > roe_ok:
            roe_score = 15

    # Debt to Equity (Aman untuk Perbankan)
    if debt is not None:
        if is_bank:
            max_score += 15
            if debt < 400:     # Threshold disesuaikan khusus bank
                debt_score = 15
            elif debt < 600:
                debt_score = 10
        else:
            max_score += 15
            if 0 <= debt < 50:
                debt_score = 15
            elif 0 <= debt < 100:
                debt_score = 10

    # Dividend (With Sustainability Check via Payout Ratio)
    if dividend_pct is not None:
        max_score += 20
        if dividend_pct > 8:
            dividend_score = 20
        elif dividend_pct > 5:
            dividend_score = 15
        elif dividend_pct > 3:
            dividend_score = 10

        # Sustainability Guard: Payout ratio > 1.0 (100%) indicates dividend trap
        if payout_ratio is not None:
            pr_val = payout_ratio if payout_ratio > 1.0 else payout_ratio * 100
            if pr_val > 100:
                dividend_score = min(dividend_score, 5)  # Cap score due to debt-funded dividend

    # Total Value Score Calculation
    raw_score = per_score + pbv_score + roe_score + debt_score + dividend_score

    if max_score > 0:
        value_score = round((raw_score / max_score) * 100)
    else:
        value_score = 0

    # ==========================
    # Growth Calculation (PEG Ratio + Earnings Growth)
    # ==========================
    earnings_growth = info.get("earningsGrowth")
    revenue_growth = info.get("revenueGrowth")
    
    growth_rate = None
    if earnings_growth is not None:
        growth_rate = round(float(earnings_growth) * 100.0, 2)
    elif revenue_growth is not None:
        growth_rate = round(float(revenue_growth) * 100.0, 2)

    growth_score = 50.0  # Netral jika data tidak tersedia
    if growth_rate is not None:
        if growth_rate > 20:
            growth_score = 100.0
        elif growth_rate > 10:
            growth_score = 80.0
        elif growth_rate > 0:
            growth_score = 65.0
        elif growth_rate == 0:
            growth_score = 50.0
        else:
            growth_score = 25.0
            # Value Trap Guard: Cap value score di 50 jika pertumbuhan laba/pendapatan negatif
            value_score = min(value_score, 50)

    # PEG Ratio Enhancement (PEG < 1.0 = Undervalued Growth Stock)
    if peg_ratio is not None and isinstance(peg_ratio, (int, float)):
        if 0 < peg_ratio < 1.0:
            growth_score = min(growth_score + 15.0, 100.0)
        elif peg_ratio > 2.5:
            growth_score = max(growth_score - 10.0, 10.0)

    # ==========================
    # Data Completeness Metric
    # ==========================
    essential_fields = [
        per is not None or info.get("trailingEps") is not None,
        debt is not None,
        roe is not None,
        pbv is not None
    ]
    data_completeness = sum(1 for f in essential_fields if f) / len(essential_fields)

    return FundamentalResult(
        per=per,
        pbv=pbv,
        roe=roe,
        debt=debt,
        dividend_pct=dividend_pct,
        per_score=per_score,
        pbv_score=pbv_score,
        roe_score=roe_score,
        debt_score=debt_score,
        dividend_score=dividend_score,
        value_score=value_score,
        max_score=max_score,
        industry=industry,
        growth_score=growth_score,
        growth_rate=growth_rate,
        data_completeness=data_completeness
    )