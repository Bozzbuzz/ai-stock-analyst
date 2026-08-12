import yfinance as yf
import pandas as pd
import numpy as np
from dataclasses import dataclass
from typing import Optional
import logging

logger = logging.getLogger("scanner.relative_strength")

@dataclass
class RelativeStrengthResult:
    return_1m: float
    return_3m: float
    return_6m: float
    ihsg_return_1m: float
    ihsg_return_3m: float
    ihsg_return_6m: float
    excess_1m: float
    excess_3m: float
    excess_6m: float
    weighted_excess: float
    rs_score: int
    rs_label: str

def _get_return(df: pd.DataFrame, days: int) -> float:
    if df is None or df.empty or len(df) < 5:
        return 0.0
    
    close = df["Close"] if "Close" in df.columns else df.iloc[:, 0]
    latest_price = float(close.iloc[-1])
    
    lookback_idx = max(0, len(close) - 1 - days)
    past_price = float(close.iloc[lookback_idx])
    
    if past_price <= 0:
        return 0.0
        
    return (latest_price - past_price) / past_price

def calculate_relative_strength(stock_df: pd.DataFrame, ihsg_df: Optional[pd.DataFrame] = None) -> RelativeStrengthResult:
    """
    Calculates stock return over 1M (21 days), 3M (63 days), and 6M (126 days),
    compares them to IHSG (^JKSE) returns over the exact same period,
    and returns numerical RS Score (0-100) and classification label.
    """
    if ihsg_df is None or ihsg_df.empty:
        try:
            ihsg_df = yf.download("^JKSE", period="1y", auto_adjust=True, progress=False)
            if isinstance(ihsg_df.columns, pd.MultiIndex):
                ihsg_df.columns = ihsg_df.columns.get_level_values(0)
        except Exception as e:
            logger.warning(f"Could not download IHSG benchmark for RS calculation: {str(e)}")
            ihsg_df = pd.DataFrame()

    # Calculate returns for 1M (21d), 3M (63d), 6M (126d)
    stock_ret_1m = _get_return(stock_df, 21)
    stock_ret_3m = _get_return(stock_df, 63)
    stock_ret_6m = _get_return(stock_df, 126)

    ihsg_ret_1m = _get_return(ihsg_df, 21)
    ihsg_ret_3m = _get_return(ihsg_df, 63)
    ihsg_ret_6m = _get_return(ihsg_df, 126)

    excess_1m = stock_ret_1m - ihsg_ret_1m
    excess_3m = stock_ret_3m - ihsg_ret_3m
    excess_6m = stock_ret_6m - ihsg_ret_6m

    # Weighting: 1M (50%), 3M (30%), 6M (20%) - emphasis on recent momentum
    weighted_excess = (0.50 * excess_1m) + (0.30 * excess_3m) + (0.20 * excess_6m)

    # Base RS score = 50. Every 1% excess return adds 2.5 points
    raw_rs_score = 50.0 + (weighted_excess * 100.0 * 2.5)
    rs_score = int(round(max(0.0, min(100.0, raw_rs_score))))

    # RS Classification Thresholds
    if rs_score >= 80:
        rs_label = "LEADER"
    elif rs_score >= 60:
        rs_label = "STRONG"
    elif rs_score >= 40:
        rs_label = "NEUTRAL"
    else:
        rs_label = "WEAK"

    return RelativeStrengthResult(
        return_1m=round(stock_ret_1m * 100.0, 2),
        return_3m=round(stock_ret_3m * 100.0, 2),
        return_6m=round(stock_ret_6m * 100.0, 2),
        ihsg_return_1m=round(ihsg_ret_1m * 100.0, 2),
        ihsg_return_3m=round(ihsg_ret_3m * 100.0, 2),
        ihsg_return_6m=round(ihsg_ret_6m * 100.0, 2),
        excess_1m=round(excess_1m * 100.0, 2),
        excess_3m=round(excess_3m * 100.0, 2),
        excess_6m=round(excess_6m * 100.0, 2),
        weighted_excess=round(weighted_excess * 100.0, 2),
        rs_score=rs_score,
        rs_label=rs_label
    )
