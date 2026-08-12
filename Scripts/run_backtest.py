#!/usr/bin/env python3
"""
CLI Runner for V11 Rolling Window Backtesting Engine
Executes walk-forward strategy backtest and outputs 5 key performance metrics.
"""

import sys
import os
import argparse

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.backtest import run_backtest

def main():
    parser = argparse.ArgumentParser(description="AI Stock Analyst - V11 Strategy Backtesting Engine")
    parser.add_argument("--ticker", type=str, default="BBCA.JK", help="Stock ticker symbol (e.g., BBCA.JK, ADRO.JK)")
    args = parser.parse_args()

    ticker = args.ticker.upper()
    if "." not in ticker:
        ticker += ".JK"

    print("=" * 70)
    print(f"  V11 STRATEGY BACKTESTING ENGINE — {ticker}")
    print("=" * 70)
    print("Executing walk-forward historical simulation (Index 50 to N)...")
    
    result = run_backtest(ticker)
    
    print("\n--- PERFORMANCE SUMMARY ---")
    print(f" Ticker Symbol     : {result.ticker}")
    print(f" Total Trades      : {len(result.trades)}")
    print(f" Win Rate          : {result.win_rate:.2f}%")
    print(f" Average Return    : {result.average_return:+.2f}% per trade")
    print(f" Cumulative Return : {result.total_cum_return:+.2f}%")
    print(f" Sharpe Ratio      : {result.sharpe_ratio:.2f}")
    print(f" Max Drawdown      : {result.max_drawdown:.2f}%")
    print(f" Status Summary    : {result.performance_summary}")
    print("=" * 70)

if __name__ == "__main__":
    main()
