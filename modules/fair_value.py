import math


from providers import FairValueResult

def calculate_fair_value(info, current_price):

    eps = info.get("trailingEps")
    book_value = info.get("bookValue")
    industry = info.get("industry", "")
    sector = info.get("sector", "")

    # Identify sector profiles
    is_bank = "Bank" in industry or "Financial" in sector
    is_tech = "Tech" in industry or "Technology" in sector or "Software" in industry
    is_mining = "Mining" in industry or "Energy" in sector or "Oil" in industry
    is_consumer = "Consumer" in industry or "Consumer" in sector or "Defensive" in sector or "Food" in industry or "Retail" in industry or "Cyclical" in sector

    # P/E Multiple Sector Normalization
    if is_tech:
        pe_multiple = 22.0
    elif is_mining:
        pe_multiple = 8.0
    elif is_bank:
        pe_multiple = 10.0
    elif is_consumer:
        pe_multiple = 14.0
    else:
        pe_multiple = 12.0  # Default fallback

    graham_value = None

    if (
        eps is not None
        and book_value is not None
        and eps > 0
        and book_value > 0
    ):
        graham_value = round(
            math.sqrt(22.5 * eps * book_value),
            2
        )

    pe_fair_value = None

    if eps is not None and eps > 0:
        pe_fair_value = round(
            eps * pe_multiple,
            2
        )

    intrinsic_value = None

    if graham_value is not None and pe_fair_value is not None:
        if is_bank or is_mining:
            # Asset-heavy sectors: Prioritize Graham Intrinsic Value
            intrinsic_value = round((graham_value * 0.6) + (pe_fair_value * 0.4), 2)
        elif is_tech:
            # Asset-light / growth sectors: Prioritize PE Fair Value
            intrinsic_value = round((graham_value * 0.3) + (pe_fair_value * 0.7), 2)
        else:
            # Default: 50/50 average
            intrinsic_value = round((graham_value * 0.5) + (pe_fair_value * 0.5), 2)
    elif graham_value is not None:
        intrinsic_value = graham_value
    elif pe_fair_value is not None:
        intrinsic_value = pe_fair_value

    mos = None


    if intrinsic_value is not None and intrinsic_value != 0 and current_price is not None and current_price > 0:
        mos = round(
            ((intrinsic_value - current_price)
             / intrinsic_value) * 100,
            2
        )

    if mos is None:
        if eps is not None and eps <= 0:
            status = "TIDAK DAPAT DIVALUASI (RUGI)"
        else:
            status = "UNKNOWN"

    elif mos > 30:
        status = "STRONG UNDERVALUED"

    elif mos > 10:
        status = "UNDERVALUED"

    elif mos > -10:
        status = "FAIR VALUE"

    else:
        status = "OVERVALUED"

    # =====================================
    # VALUATION BONUS & FAIR VALUE SCORE
    # =====================================

    valuation_bonus = 0
    fair_value_score = 50

    if mos is not None:
        if mos > 30:
            valuation_bonus = 15
            fair_value_score = 95
        elif mos > 20:
            valuation_bonus = 10
            fair_value_score = 85
        elif mos > 10:
            valuation_bonus = 5
            fair_value_score = 75
        elif mos > 0:
            fair_value_score = 65
        elif mos > -10:
            fair_value_score = 55
        elif mos > -20:
            fair_value_score = 45
        elif mos > -30:
            fair_value_score = 30
        else:
            fair_value_score = 15

    return FairValueResult(
        eps=eps,
        book_value=book_value,
        graham_value=graham_value,
        pe_fair_value=pe_fair_value,
        intrinsic_value=intrinsic_value,
        margin_of_safety=mos,
        valuation_status=status,
        valuation_bonus=valuation_bonus,
        fair_value_score=fair_value_score
    )