import pytest
import pandas as pd
import numpy as np
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.ranking import calculate_smart_ranking_score, calculate_liquidity_metrics

def test_liquidity_hard_filter():
    days = 30
    dates = pd.date_range(end="2026-08-11", periods=days)
    
    # High liquidity stock (Price=5000, Volume=1,000,000 -> Turnover=5 Miliar/day)
    df_high = pd.DataFrame({
        "Close": np.full(days, 5000.0),
        "Volume": np.full(days, 1_000_000)
    }, index=dates)

    avg_turnover, liq_score, is_excluded = calculate_liquidity_metrics(df_high)
    assert avg_turnover == 5_000_000_000
    assert is_excluded is False
    assert liq_score >= 70

    # Low liquidity illiquid stock (Price=100, Volume=1000 -> Turnover=100,000/day < 500jt)
    df_low = pd.DataFrame({
        "Close": np.full(days, 100.0),
        "Volume": np.full(days, 1000)
    }, index=dates)

    avg_turnover_low, liq_score_low, is_excluded_low = calculate_liquidity_metrics(df_low)
    assert avg_turnover_low == 100_000
    assert is_excluded_low is True
    assert liq_score_low == 0

def test_smart_ranking_weights():
    days = 30
    dates = pd.date_range(end="2026-08-11", periods=days)
    df_high = pd.DataFrame({
        "Close": np.full(days, 5000.0),
        "Volume": np.full(days, 1_000_000)
    }, index=dates)

    res = calculate_smart_ranking_score(
        existing_final_score=80,
        rs_score=80,
        fair_value_score=80,
        stock_df=df_high
    )

    # 80*0.55 + 80*0.2 + 80*0.15 + 70*0.10 = 44 + 16 + 12 + 7 = 79
    assert res.smart_score == 79
    assert res.is_excluded_by_liquidity is False
