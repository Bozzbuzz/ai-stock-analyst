import pytest
import pandas as pd
import numpy as np
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.relative_strength import calculate_relative_strength

def test_relative_strength_calculation():
    # Construct synthetic prices for 150 trading days
    days = 150
    dates = pd.date_range(end="2026-08-11", periods=days)
    
    # Stock prices going from 100 to 200 (100% gain over 150 days)
    stock_prices = np.linspace(100.0, 200.0, days)
    stock_df = pd.DataFrame({"Close": stock_prices}, index=dates)

    # IHSG prices flat at 7000
    ihsg_prices = np.full(days, 7000.0)
    ihsg_df = pd.DataFrame({"Close": ihsg_prices}, index=dates)

    result = calculate_relative_strength(stock_df, ihsg_df)

    assert result.return_1m > 0
    assert result.ihsg_return_1m == 0.0
    assert result.excess_1m > 0
    assert result.rs_score >= 80
    assert result.rs_label == "LEADER"

def test_relative_strength_weak():
    days = 150
    dates = pd.date_range(end="2026-08-11", periods=days)

    # Stock drops from 200 to 100
    stock_prices = np.linspace(200.0, 100.0, days)
    stock_df = pd.DataFrame({"Close": stock_prices}, index=dates)

    # IHSG up from 6000 to 7500
    ihsg_prices = np.linspace(6000.0, 7500.0, days)
    ihsg_df = pd.DataFrame({"Close": ihsg_prices}, index=dates)

    result = calculate_relative_strength(stock_df, ihsg_df)

    assert result.excess_1m < 0
    assert result.rs_score < 40
    assert result.rs_label == "WEAK"
