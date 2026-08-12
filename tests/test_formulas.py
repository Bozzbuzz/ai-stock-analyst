import pytest
import sys
import os

# Append root directory to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.fair_value import calculate_fair_value
from modules.risk import calculate_risk
from modules.fundamental import calculate_fundamental

def test_graham_value_and_mos():
    # Test PGAS-like mock info (after currency normalization)
    info = {
        "trailingEps": 178.94,
        "bookValue": 2081.43,
        "industry": "Utilities",
        "sector": "Utilities"
    }
    current_price = 1510.0
    res = calculate_fair_value(info, current_price)
    
    assert res.eps == 178.94
    assert res.book_value == 2081.43
    # Graham Value = sqrt(22.5 * 178.94 * 2081.43) = 2894.85
    assert abs(res.graham_value - 2894.85) < 0.1
    # PE Fair Value = 178.94 * 12 = 2147.28
    assert abs(res.pe_fair_value - 2147.28) < 0.1
    # Intrinsic Value (Utilities default 50/50 blend) = (2894.85 + 2147.28) / 2 = 2521.06
    assert abs(res.intrinsic_value - 2521.07) < 0.1
    # MOS = ((2521.07 - 1510) / 2521.07) * 100 = 40.10%
    assert abs(res.margin_of_safety - 40.1) < 0.1
    assert res.valuation_status == "STRONG UNDERVALUED"
    assert res.valuation_bonus == 15

def test_sector_fair_value_weighting():
    # Test Bank sector (Asset-heavy, prioritizes Graham 60/40)
    info_bank = {
        "trailingEps": 389.06,
        "bookValue": 2246.08,
        "industry": "Banks-Regional",
        "sector": "Financial Services"
    }
    res_bank = calculate_fair_value(info_bank, 3090.0)
    # Graham = sqrt(22.5 * 389.06 * 2246.08) = 4434.17
    # PE Fair Value = 389.06 * 10 (Bank PE multiple is 10) = 3890.6
    # Weighted Intrinsic = (4434.17 * 0.6) + (3890.6 * 0.4) = 2660.50 + 1556.24 = 4216.74
    assert abs(res_bank.intrinsic_value - 4216.74) < 0.1

    # Test Tech sector (Asset-light, prioritizes PE Fair Value 30/70)
    info_tech = {
        "trailingEps": 5.0,
        "bookValue": 10.0,
        "industry": "Software-Application",
        "sector": "Technology"
    }
    res_tech = calculate_fair_value(info_tech, 100.0)
    # Graham = sqrt(22.5 * 5.0 * 10.0) = 33.54
    # PE Fair Value = 5.0 * 22 (Tech PE multiple is 22) = 110.0
    # Weighted Intrinsic = (33.54 * 0.3) + (110.0 * 0.7) = 10.06 + 77.0 = 87.06
    assert abs(res_tech.intrinsic_value - 87.06) < 0.1

def test_risk_calculations():
    # Normal case: price=1510, support=1504, resistance=1580
    # tp1 = 1580 * 0.98 = 1548
    # buy_low = support * 0.98 = 1474
    # buy_high = support * 1.02 = 1534
    # stop_loss = buy_low * 0.97 = 1430
    res = calculate_risk(1510.0, 1504.0, 1580.0)
    assert res.buy_low == 1474
    assert res.buy_high == 1534
    assert res.stop_loss == 1430
    assert res.tp1 == 1548
    # risk = price - stop_loss = 1510 - 1430 = 80
    # reward = tp1 - price = 1548 - 1510 = 38
    # rr_ratio = reward / risk = 38 / 80 = 0.47 (due to float representation rounding)
    assert res.risk == 80
    assert res.reward == 38
    assert res.rr_ratio == 0.47
    assert res.risk_score == 40  # R/R < 1.0 caps score at 40

def test_fundamental_scoring_sectors():
    # Test Bank
    info_bank = {
        "trailingPE": 7.5,
        "priceToBook": 1.2,
        "returnOnEquity": 0.16,
        "debtToEquity": 150.0,
        "dividendYield": 0.05,
        "industry": "Banks-Regional",
        "sector": "Financial Services"
    }
    res = calculate_fundamental(info_bank)
    # PER = 7.5 < 8 (pe_ideal) -> 20 score
    # PBV = 1.2 < 1.8 (pb_good) -> 15 score
    # ROE = 16% > 15 (roe_ideal) -> 25 score
    # Debt = 150 < 400 (bank threshold) -> 15 score
    # Dividend = 5% (not > 5, but > 3) -> 10 score
    # Raw = 20+15+25+15+10 = 85. Max = 100. value_score = 85
    assert res.value_score == 85
    assert res.per_score == 20
    assert res.pbv_score == 15
    assert res.roe_score == 25

def test_v8_2_scoring_model():
    from modules.scoring import calculate_final_score

    # Case 1: Same stock metrics (Value 80, Tech 80, Risk 80), different Market Score
    res_bull = calculate_final_score(value_score=80, technical_score=80, risk_score=80, market_score=90)
    res_bear = calculate_final_score(value_score=80, technical_score=80, risk_score=80, market_score=30)

    # Bull Market Final Score: 80*0.4 + 80*0.25 + 80*0.2 + 90*0.15 = 32 + 20 + 16 + 13.5 = 81.5 -> round half to even = 82
    # Bear Market Final Score: 80*0.4 + 80*0.25 + 80*0.2 + 30*0.15 = 32 + 20 + 16 + 4.5 = 72.5 -> round half to even = 72
    assert res_bull.final_score == 82
    assert res_bear.final_score == 72
    assert res_bull.final_score > res_bear.final_score

    # Case 2: Circuit Breaker when risk_score <= 40 (capped at 55)
    res_risky = calculate_final_score(value_score=90, technical_score=90, risk_score=30, market_score=90)
    assert res_risky.final_score <= 55
    assert res_risky.capped_by_circuit_breaker is True

def test_eps_currency_normalization():
    # Test EPS normalization when EPS is in USD ($0.0155) while price is in IDR (Rp 2530)
    from providers import YahooProvider
    provider = YahooProvider()
    
    # Mock stock info with USD EPS ($0.0155) and USD Book Value ($0.17)
    mock_info = {
        "symbol": "ADRO.JK",
        "currency": "IDR",
        "currentPrice": 2530.0,
        "trailingEps": 0.0155,
        "bookValue": 0.17
    }
    
    # Run fair value calculation with normalized values
    # Conversion with ~15,500 rate: EPS = ~240.25, BVPS = ~2635
    normalized_eps = 0.0155 * 15500.0  # 240.25
    normalized_bv = 0.17 * 15500.0     # 2635.0
    
    res = calculate_fair_value({
        "trailingEps": normalized_eps,
        "bookValue": normalized_bv,
        "industry": "Mining",
        "sector": "Energy"
    }, 2530.0)

    assert res.intrinsic_value > 2000.0
    assert res.margin_of_safety > -50.0


def test_consumer_cyclical_sector_classification():
    # Test BUKA.JK Consumer Cyclical sector classification (Internet Retail)
    info_buka = {
        "trailingEps": 18.35,
        "bookValue": 264.58,
        "industry": "Internet Retail",
        "sector": "Consumer Cyclical"
    }
    res = calculate_fair_value(info_buka, 118.0)
    # PE Fair Value = 18.35 * 14.0 (Consumer PE multiple 14.0) = 256.90
    assert abs(res.pe_fair_value - 256.90) < 0.1
    # Graham Value = sqrt(22.5 * 18.35 * 264.58) = 330.51
    assert abs(res.graham_value - 330.51) < 0.1
    # 50/50 Average Intrinsic = (330.51 + 256.90) / 2 = 293.71
    assert abs(res.intrinsic_value - 293.71) < 0.1


