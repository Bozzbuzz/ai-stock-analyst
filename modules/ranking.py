import pandas as pd
from dataclasses import dataclass
from typing import Dict, Any, List, Tuple

@dataclass
class SmartRankingResult:
    existing_final_score: int
    rs_score: int
    fair_value_score: int
    liquidity_score: int
    avg_daily_turnover: float
    smart_score: int
    is_excluded_by_liquidity: bool

def calculate_liquidity_metrics(stock_df: pd.DataFrame, days: int = 20) -> Tuple[float, int, bool]:
    """
    Calculates Average Daily Turnover (Volume * Close) over last `days` trading days,
    converts to Liquidity Score (0-100), and checks the Rp 500 Juta Hard Filter.
    """
    if stock_df is None or stock_df.empty:
        return 0.0, 0, True

    close = stock_df["Close"] if "Close" in stock_df.columns else stock_df.iloc[:, 0]
    volume = stock_df["Volume"] if "Volume" in stock_df.columns else stock_df.iloc[:, 5]

    turnover = (close * volume).iloc[-days:]
    avg_turnover = float(turnover.mean()) if len(turnover) > 0 else 0.0

    # Hard Filter threshold: Rp 500 Juta
    is_excluded = avg_turnover < 500_000_000

    # Liquidity Score calculation
    if avg_turnover >= 50_000_000_000:
        liq_score = 100
    elif avg_turnover >= 10_000_000_000:
        liq_score = 85
    elif avg_turnover >= 1_000_000_000:
        liq_score = 70
    elif avg_turnover >= 500_000_000:
        liq_score = 50
    else:
        liq_score = 0

    return avg_turnover, liq_score, is_excluded

def calculate_smart_ranking_score(
    existing_final_score: int,
    rs_score: int,
    fair_value_score: int,
    stock_df: pd.DataFrame
) -> SmartRankingResult:
    """
    V9 Smart Watchlist Ranking:
    Formula: (Existing Final Score * 55%) + (Relative Strength * 20%) + (Fair Value * 15%) + (Liquidity * 10%)
    Hard Filter: Exclude if Average Daily Turnover < Rp 500 Million.
    """
    avg_turnover, liq_score, is_excluded = calculate_liquidity_metrics(stock_df)

    raw_smart = (
        (existing_final_score * 0.55)
        + (rs_score * 0.20)
        + (fair_value_score * 0.15)
        + (liq_score * 0.10)
    )

    smart_score = int(round(raw_smart))

    return SmartRankingResult(
        existing_final_score=existing_final_score,
        rs_score=rs_score,
        fair_value_score=fair_value_score,
        liquidity_score=liq_score,
        avg_daily_turnover=avg_turnover,
        smart_score=smart_score,
        is_excluded_by_liquidity=is_excluded
    )
