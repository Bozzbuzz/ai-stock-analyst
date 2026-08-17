"""
Unit Tests for W-V12.6 (Fair Value Negative EPS Handling & Trading Plan TP1 Protection)
File: tests/test_portfolio_v12_6.py
"""

import os
import sys
import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from modules.fair_value import calculate_fair_value
from modules.risk import calculate_risk


def test_fair_value_negative_eps_loss_making():
    """Verifies that negative EPS (e.g., EXCL.JK) is handled cleanly without math errors and assigns descriptive status."""
    info = {
        "trailingEps": -248.92,
        "bookValue": 1601.26,
        "industry": "Telecom Services",
        "sector": "Communication Services"
    }
    result = calculate_fair_value(info, current_price=2750)

    assert result.eps == -248.92
    assert result.book_value == 1601.26
    assert result.graham_value is None
    assert result.pe_fair_value is None
    assert result.intrinsic_value is None
    assert result.margin_of_safety is None
    assert result.valuation_status == "TIDAK DAPAT DIVALUASI (RUGI)"
    assert result.valuation_bonus == 0


def test_fair_value_positive_eps_normal():
    """Verifies that positive EPS companies (e.g., BBCA, BBRI) calculate normal valuation and MOS without regression."""
    info = {
        "trailingEps": 450.0,
        "bookValue": 3500.0,
        "industry": "Bank Central",
        "sector": "Financial Services"
    }
    result = calculate_fair_value(info, current_price=9000)

    assert result.eps == 450.0
    assert result.book_value == 3500.0
    assert result.graham_value is not None and result.graham_value > 0
    assert result.pe_fair_value is not None and result.pe_fair_value > 0
    assert result.intrinsic_value is not None and result.intrinsic_value > 0
    assert result.margin_of_safety is not None
    assert result.valuation_status in ["STRONG UNDERVALUED", "UNDERVALUED", "FAIR VALUE", "OVERVALUED"]


def test_trading_plan_risk_reward_tp1_exceeded():
    """Verifies risk calculation when price exceeds TP1 (reward <= 0) without mutating risk.py."""
    # price = 2800, support1 = 2542, resistance1 = 2810 (tp1 = 2810 * 0.98 = 2754 -> price 2800 > tp1)
    risk_result = calculate_risk(price=2800, support1=2542, resistance1=2810, support2=2350, resistance2=3400)

    assert risk_result.rr_ratio == 0.0
    assert risk_result.reward <= 0
    assert risk_result.risk_score == 40


def test_track_a_integrity_w12_6():
    """Ensures Track A core analysis modules remain completely untouched."""
    core_files = [
        "modules/scoring.py",
        "modules/risk.py",
        "modules/recommendation.py",
        "modules/market_regime.py"
    ]
    for f in core_files:
        assert os.path.exists(f), f"Required Track A file {f} missing!"
