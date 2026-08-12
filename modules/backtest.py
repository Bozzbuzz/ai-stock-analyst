import numpy as np
import pandas as pd
import yfinance as yf
from scipy import stats
from dataclasses import dataclass
from typing import List, Dict, Any, Optional
import logging

logger = logging.getLogger("scanner.backtest")

@dataclass
class BacktestTrade:
    entry_date: str
    exit_date: str
    entry_price: float
    exit_price: float
    return_pct: float
    holding_days: int
    exit_reason: str

@dataclass
class BacktestResult:
    ticker: str
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    average_return: float
    total_cum_return: float
    max_drawdown: float
    sharpe_ratio: float
    trades: List[BacktestTrade]
    equity_curve: List[float]
    performance_summary: Dict[str, Any]

def run_backtest(
    ticker: str,
    df: Optional[pd.DataFrame] = None,
    initial_capital: float = 100_000_000,
    holding_period: int = 20,
    stop_loss_pct: float = 0.05,
    take_profit_pct: float = 0.10,
    risk_free_rate: float = 0.06
) -> BacktestResult:
    """
    V11 Backtesting Engine:
    Executes rolling window strategy test over historical OHLCV data.
    Computes Win Rate, Average Return, Sharpe Ratio, Max Drawdown, and Performance Summary.
    """
    if df is None:
        try:
            download_ticker = ticker.upper()
            if "." not in download_ticker:
                download_ticker += ".JK"
            df = yf.download(download_ticker, period="1y", auto_adjust=True, progress=False)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
        except Exception as e:
            logger.error(f"Failed to download backtest data for {ticker}: {e}")
            df = pd.DataFrame()

    if df is None or df.empty or len(df) < 60:
        return BacktestResult(
            ticker=ticker,
            total_trades=0,
            winning_trades=0,
            losing_trades=0,
            win_rate=0.0,
            average_return=0.0,
            total_cum_return=0.0,
            max_drawdown=0.0,
            sharpe_ratio=0.0,
            trades=[],
            equity_curve=[initial_capital],
            performance_summary={"status": "Insufficient data"}
        )

    # Ensure clean columns
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    close = df["Close"]
    
    # Calculate indicators over historical series
    ema20 = close.ewm(span=20, adjust=False).mean()
    ema50 = close.ewm(span=50, adjust=False).mean()
    
    # Calculate daily returns
    daily_returns = close.pct_change().dropna()

    trades: List[BacktestTrade] = []
    equity = initial_capital
    equity_curve = [initial_capital]

    i = 50
    n = len(df)

    while i < n - 1:
        current_price = float(close.iloc[i])
        current_ema20 = float(ema20.iloc[i])
        current_ema50 = float(ema50.iloc[i])

        # Entry signal: Trend is bullish (Price > EMA20 and EMA20 > EMA50)
        is_buy_signal = (current_price > current_ema20) and (current_ema20 > current_ema50)

        if is_buy_signal:
            entry_idx = i
            entry_price = current_price
            entry_date = str(df.index[entry_idx])[:10]

            exit_idx = min(entry_idx + holding_period, n - 1)
            exit_reason = "HOLD_EXPIRED"
            exit_price = float(close.iloc[exit_idx])

            # Check daily price action during holding period for Stop Loss or Take Profit
            for h in range(entry_idx + 1, exit_idx + 1):
                p = float(close.iloc[h])
                ret = (p - entry_price) / entry_price
                if ret <= -stop_loss_pct:
                    exit_idx = h
                    exit_price = p
                    exit_reason = "STOP_LOSS"
                    break
                elif ret >= take_profit_pct:
                    exit_idx = h
                    exit_price = p
                    exit_reason = "TAKE_PROFIT"
                    break

            exit_date = str(df.index[exit_idx])[:10]
            trade_ret = (exit_price - entry_price) / entry_price
            holding_days = exit_idx - entry_idx

            trades.append(BacktestTrade(
                entry_date=entry_date,
                exit_date=exit_date,
                entry_price=round(entry_price, 2),
                exit_price=round(exit_price, 2),
                return_pct=round(trade_ret * 100.0, 2),
                holding_days=holding_days,
                exit_reason=exit_reason
            ))

            equity *= (1.0 + trade_ret)
            equity_curve.append(equity)

            # Skip past trade holding period
            i = exit_idx + 1
        else:
            i += 1

    # Calculate Quantitative Summary Metrics
    total_trades = len(trades)
    if total_trades > 0:
        winning_trades = sum(1 for t in trades if t.return_pct > 0)
        losing_trades = sum(1 for t in trades if t.return_pct <= 0)
        win_rate = round((winning_trades / total_trades) * 100.0, 2)
        avg_ret = round(float(np.mean([t.return_pct for t in trades])), 2)
    else:
        winning_trades = 0
        losing_trades = 0
        win_rate = 0.0
        avg_ret = 0.0

    total_cum_ret = round(((equity - initial_capital) / initial_capital) * 100.0, 2)

    # Max Drawdown calculation on equity curve
    eq_arr = np.array(equity_curve)
    peak = np.maximum.accumulate(eq_arr)
    drawdowns = (eq_arr - peak) / peak
    max_dd = round(float(np.min(drawdowns)) * 100.0, 2)

    # Sharpe Ratio calculation
    if len(daily_returns) > 1 and daily_returns.std() > 0:
        rf_daily = risk_free_rate / 252.0
        excess_daily = daily_returns - rf_daily
        sharpe = float((excess_daily.mean() / excess_daily.std()) * np.sqrt(252))
        sharpe_ratio = round(sharpe, 2)
    else:
        sharpe_ratio = 0.0

    # Calculate scipy statistical metrics (Skewness & Value-at-Risk)
    return_skewness = round(float(stats.skew(daily_returns)), 2) if len(daily_returns) > 3 else 0.0
    var_95 = round(float(np.percentile(daily_returns, 5)) * 100.0, 2) if len(daily_returns) > 3 else 0.0

    performance_summary = {
        "ticker": ticker,
        "total_trades": total_trades,
        "win_rate_pct": win_rate,
        "average_trade_return_pct": avg_ret,
        "cumulative_return_pct": total_cum_ret,
        "max_drawdown_pct": max_dd,
        "sharpe_ratio": sharpe_ratio,
        "return_skewness": return_skewness,
        "value_at_risk_95_pct": var_95,
        "initial_capital": initial_capital,
        "final_capital": round(equity, 2)
    }

    return BacktestResult(
        ticker=ticker,
        total_trades=total_trades,
        winning_trades=winning_trades,
        losing_trades=losing_trades,
        win_rate=win_rate,
        average_return=avg_ret,
        total_cum_return=total_cum_ret,
        max_drawdown=max_dd,
        sharpe_ratio=sharpe_ratio,
        trades=trades,
        equity_curve=equity_curve,
        performance_summary=performance_summary
    )
