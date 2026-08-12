import pytest
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.portfolio import build_portfolio, resolve_sector

def test_sector_resolution_hierarchy():
    # 1. Yahoo Finance sector available
    assert resolve_sector("BBRI.JK", "Financial Services") == "Financial Services"
    
    # 2. Yahoo Finance missing, fallback to sector_mapping.json
    assert resolve_sector("BBRI.JK", None) == "Financial Services"
    assert resolve_sector("TLKM.JK", "") == "Communication Services"
    
    # 3. Neither available -> Unknown
    assert resolve_sector("XYZ123.JK", None) == "Unknown"

def test_c_level_4_banking_stocks_concentration_test():
    """
    Explicit test case mandated by C-Level:
    4 banking stocks must yield LOW diversification score because sector concentration is 100%.
    """
    bank_candidates = [
        {"Ticker": "BBRI.JK", "Sector": "Financial Services", "SmartScore": 80, "RiskScore": 70},
        {"Ticker": "BBCA.JK", "Sector": "Financial Services", "SmartScore": 75, "RiskScore": 75},
        {"Ticker": "BMRI.JK", "Sector": "Financial Services", "SmartScore": 78, "RiskScore": 68},
        {"Ticker": "BBNI.JK", "Sector": "Financial Services", "SmartScore": 72, "RiskScore": 65},
    ]

    res = build_portfolio(bank_candidates, total_capital=100_000_000)

    assert len(res.items) == 4
    assert res.sector_hhi == 1.0  # 100% Banking
    assert res.diversification_score <= 40  # Must be LOW
    assert res.diversification_label == "LOW"

def test_well_diversified_portfolio():
    diversified_candidates = [
        {"Ticker": "BBRI.JK", "Sector": "Financial Services", "SmartScore": 80, "RiskScore": 70},
        {"Ticker": "TLKM.JK", "Sector": "Communication Services", "SmartScore": 75, "RiskScore": 75},
        {"Ticker": "ASII.JK", "Sector": "Consumer Cyclical", "SmartScore": 78, "RiskScore": 68},
        {"Ticker": "ADRO.JK", "Sector": "Energy", "SmartScore": 72, "RiskScore": 65},
    ]

    res = build_portfolio(diversified_candidates, total_capital=100_000_000)

    assert res.sector_hhi == 0.25  # 4 different sectors (25% each)
    assert res.diversification_score >= 70
    assert res.diversification_label == "HIGH"
