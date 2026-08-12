import pytest
import pandas as pd
import numpy as np
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.backtest import run_backtest

def test_backtest_engine_execution():
    days = 250
    dates = pd.date_range(end="2026-08-11", periods=days)
    
    # Generate realistic trending price data
    np.random.seed(42)
    price_changes = np.random.normal(loc=0.001, scale=0.015, size=days)
    prices = 1000.0 * np.cumprod(1.0 + price_changes)

    df = pd.DataFrame({
        "Close": prices,
        "Volume": np.random.randint(100000, 1000000, size=days)
    }, index=dates)

    res = run_backtest("TEST.JK", df, initial_capital=100_000_000)

    assert res.ticker == "TEST.JK"
    assert isinstance(res.total_trades, int)
    assert isinstance(res.win_rate, float)
    assert isinstance(res.sharpe_ratio, float)
    assert isinstance(res.max_drawdown, float)
    assert "win_rate_pct" in res.performance_summary
    assert res.max_drawdown <= 0.0  # Max drawdown is 0 or negative
