"""
Unit & Integration Tests for W-V26 Market Intelligence Fixes:
1. Bug #1: Macro & Global Commodities Dashboard is dynamically fetched from market data (Option A)
   and transparently labels live vs benchmark placeholder assets (COAL, NICKEL, CPO).
2. Bug #2: Live AI Alerts strictly displays genuine dynamic technical alerts and does NOT
   unconditionally inject fake static alerts or synthetic countdown timestamps.
3. Verification that Track A modules remain untouched (0 lines changed).
File: tests/test_wv26_market_intelligence_fixes.py
"""

import subprocess
import pandas as pd
import pytest
from unittest.mock import patch

from modules.market_intelligence import (
    fetch_macro_assets_data,
    MACRO_ASSET_SPECS,
    generate_market_intelligence
)


def _build_mock_macro_dataframe():
    """
    Constructs a synthetic MultiIndex DataFrame simulating yfinance batch download
    with known, dynamic values different from any legacy static numbers.
    """
    tickers = ["USDIDR=X", "GC=F", "CL=F", "BTC-USD", "^GSPC", "^IXIC", "^DJI", "^HSI", "^N225", "000001.SS"]
    data = {}
    for t in tickers:
        if t == "USDIDR=X":
            data[(t, "Close")] = [16700.0, 16850.0]
        elif t == "GC=F":
            data[(t, "Close")] = [2900.0, 2950.50]
        elif t == "CL=F":
            data[(t, "Close")] = [88.0, 85.36]
        elif t == "BTC-USD":
            data[(t, "Close")] = [82000.0, 84500.0]
        elif t == "^GSPC":
            data[(t, "Close")] = [5900.0, 5950.25]
        elif t == "^IXIC":
            data[(t, "Close")] = [18500.0, 18720.50]
        elif t == "^DJI":
            data[(t, "Close")] = [42000.0, 42350.10]
        elif t == "^HSI":
            data[(t, "Close")] = [19500.0, 19320.00]
        elif t == "^N225":
            data[(t, "Close")] = [38500.0, 38920.00]
        elif t == "000001.SS":
            data[(t, "Close")] = [3050.0, 3080.50]

    df = pd.DataFrame(data)
    df.columns = pd.MultiIndex.from_tuples(df.columns, names=["Ticker", "Price"])
    return df


def test_wv26_macro_assets_live_data_dynamic_mock():
    """
    Bug #1: Verifies fetch_macro_assets_data parses real-time market data dynamically from yfinance
    output, producing values that reflect the input dataset rather than static frozen literals.
    """
    mock_df = _build_mock_macro_dataframe()
    results = fetch_macro_assets_data(macro_df=mock_df)

    assert len(results) == 13
    res_dict = {item["symbol"]: item for item in results}

    # USD/IDR check: 16,850 vs prev 16,700 (+0.90%)
    usd = res_dict["USD/IDR"]
    assert usd["value"] == "16,850"
    assert usd["change"] == "+0.90%"
    assert usd["is_live"] is True
    assert usd["is_static_placeholder"] is False
    assert "Yahoo Finance (Live)" in usd["source"]

    # GOLD check: $2,950.50 vs prev $2,900.00 (+1.74%)
    gold = res_dict["GOLD"]
    assert gold["value"] == "$2,950.50"
    assert gold["change"] == "+1.74%"
    assert gold["impact"] == "Bullish"
    assert gold["is_live"] is True
    assert gold["is_static_placeholder"] is False

    # OIL (WTI) check: $85.36 vs prev $88.00 (-3.00%)
    oil = res_dict["OIL (WTI)"]
    assert oil["value"] == "$85.36"
    assert oil["change"] == "-3.00%"
    assert oil["impact"] == "Bearish"
    assert oil["is_live"] is True

    # S&P 500 check: 5,950.25 vs prev 5,900.00 (+0.85%)
    sp = res_dict["S&P 500"]
    assert sp["value"] == "5,950.25"
    assert sp["change"] == "+0.85%"
    assert sp["is_live"] is True

    # BTC/USD check: $84,500 vs prev $82,000 (+3.05%)
    btc = res_dict["BTC/USD"]
    assert btc["value"] == "$84,500"
    assert btc["is_live"] is True


def test_wv26_macro_assets_transparent_placeholders_for_unsupported_commodities():
    """
    Bug #1: Verifies commodities without free public live feeds (COAL, NICKEL, CPO)
    are transparently tagged with is_live=False, is_static_placeholder=True, and clear source labels.
    """
    mock_df = _build_mock_macro_dataframe()
    results = fetch_macro_assets_data(macro_df=mock_df)
    res_dict = {item["symbol"]: item for item in results}

    for sym in ["COAL (NEWC)", "NICKEL", "CPO"]:
        assert sym in res_dict
        item = res_dict[sym]
        assert item["is_live"] is False
        assert item["is_static_placeholder"] is True
        assert item["source"] == "Acuan Pasar / Estimasi"


def test_wv26_macro_assets_offline_fallback_handling():
    """
    Bug #1: Verifies offline/error resiliency — when yfinance fails or is unmocked in sandbox,
    all 13 assets cleanly fall back with is_live=False and source='Data Acuan (Offline)' without crashing.
    """
    with patch("yfinance.download", side_effect=Exception("Network unreachable in sandbox")):
        results = fetch_macro_assets_data(macro_df=None)
        assert len(results) == 13
        for item in results:
            if item["symbol"] in ["COAL (NEWC)", "NICKEL", "CPO"]:
                assert item["is_live"] is False
                assert item["source"] == "Acuan Pasar / Estimasi"
            else:
                assert item["is_live"] is False
                assert item["is_static_placeholder"] is True
                assert item["source"] == "Data Acuan (Offline)"


def test_wv26_ai_alerts_no_unconditional_fallback_mixing():
    """
    Bug #2: Verifies that when genuine dynamic technical alerts are detected from market data,
    the system does NOT mix the 4 static fallback alerts (BBCA, BMRI, AMMN, UNVR) into the feed.
    """
    # Create synthetic daily technical data that triggers a dynamic breakout alert for 'TEST1'
    dates = pd.date_range("2026-01-01", periods=100, freq="B")
    mock_series = pd.Series([1000.0] * 99 + [1200.0], index=dates)
    vol_series = pd.Series([100000] * 99 + [500000], index=dates)

    # We patch yf.download inside generate_market_intelligence to return valid data for 1 stock and IHSG
    mock_stock_df = pd.DataFrame({
        "Close": mock_series,
        "Open": mock_series,
        "High": mock_series * 1.02,
        "Low": mock_series * 0.98,
        "Volume": vol_series
    })
    mock_ihsg_df = pd.DataFrame({
        "Close": pd.Series([7200.0] * 100, index=dates),
        "Open": pd.Series([7200.0] * 100, index=dates),
        "High": pd.Series([7250.0] * 100, index=dates),
        "Low": pd.Series([7180.0] * 100, index=dates),
        "Volume": pd.Series([5000000] * 100, index=dates)
    })

    tickers_data = {}
    from modules.market_intelligence import SECTOR_MAP_12
    for sec, tickers in SECTOR_MAP_12.items():
        for t in tickers:
            tickers_data[(t, "Close")] = mock_series
            tickers_data[(t, "Open")] = mock_series
            tickers_data[(t, "High")] = mock_series * 1.02
            tickers_data[(t, "Low")] = mock_series * 0.98
            tickers_data[(t, "Volume")] = vol_series
    tickers_data[("^JKSE", "Close")] = mock_ihsg_df["Close"]
    tickers_data[("^JKSE", "Open")] = mock_ihsg_df["Open"]
    tickers_data[("^JKSE", "High")] = mock_ihsg_df["High"]
    tickers_data[("^JKSE", "Low")] = mock_ihsg_df["Low"]
    tickers_data[("^JKSE", "Volume")] = mock_ihsg_df["Volume"]

    combined_df = pd.DataFrame(tickers_data)
    combined_df.columns = pd.MultiIndex.from_tuples(combined_df.columns, names=["Ticker", "Price"])

    with patch("yfinance.download", side_effect=lambda *a, **kw: combined_df.copy()):
        with patch("modules.market_intelligence.fetch_macro_assets_data", return_value=[]):
            res = generate_market_intelligence()

            assert "error" not in res
            alerts = res.get("ai_alerts", [])
            assert len(alerts) > 0

            # Verify that none of the alerts are the static fallback strings
            for alert in alerts:
                assert alert.get("is_dynamic") is True
                # The old fake static message had hardcoded: 'menembus resisten kunci 9,850'
                assert "menembus resisten kunci 9,850" not in alert["msg"]
                assert "Akumulasi asing bersih > Rp 120B" not in alert["msg"]


def test_wv26_ai_alerts_empty_state_when_no_dynamic_triggers():
    """
    Bug #2: Verifies that when no technical triggers are met (dynamic_alerts is empty),
    the system returns an honest empty list ai_alerts = [] rather than fabricating fake alerts.
    """
    # Normal oscillating market data with RSI ~ 50, rel_vol = 1.0, below 52W high
    dates = pd.date_range("2026-01-01", periods=100, freq="B")
    mock_close = pd.Series([1000.0 if i % 2 == 0 else 1010.0 for i in range(100)], index=dates)
    mock_high = pd.Series([2000.0] + [1050.0] * 99, index=dates)
    mock_low = pd.Series([500.0] + [950.0] * 99, index=dates)
    vol_series = pd.Series([10000] * 100, index=dates)

    tickers_data = {}
    from modules.market_intelligence import SECTOR_MAP_12
    for sec, tickers in SECTOR_MAP_12.items():
        for t in tickers:
            tickers_data[(t, "Close")] = mock_close
            tickers_data[(t, "Open")] = mock_close
            tickers_data[(t, "High")] = mock_high
            tickers_data[(t, "Low")] = mock_low
            tickers_data[(t, "Volume")] = vol_series
    tickers_data[("^JKSE", "Close")] = mock_close
    tickers_data[("^JKSE", "Open")] = mock_close
    tickers_data[("^JKSE", "High")] = mock_high
    tickers_data[("^JKSE", "Low")] = mock_low
    tickers_data[("^JKSE", "Volume")] = vol_series

    combined_df = pd.DataFrame(tickers_data)
    combined_df.columns = pd.MultiIndex.from_tuples(combined_df.columns, names=["Ticker", "Price"])

    with patch("yfinance.download", side_effect=lambda *a, **kw: combined_df.copy()):
        with patch("modules.market_intelligence.fetch_macro_assets_data", return_value=[]):
            res = generate_market_intelligence()
            assert "error" not in res
            alerts = res.get("ai_alerts", [])
            # Assert honest empty state: no fabricated alerts
            assert alerts == []


def test_wv26_track_a_integrity():
    """
    Batasan Keras: Verifies Track A modules remain completely untouched.
    """
    track_a_files = [
        "modules/scoring.py",
        "modules/risk.py",
        "modules/recommendation.py",
        "modules/market_regime.py"
    ]
    proc = subprocess.run(
        ["git", "diff", "--name-only", "HEAD", "--"] + track_a_files,
        capture_output=True,
        text=True
    )
    diff_output = proc.stdout.strip()
    assert diff_output == "", f"Track A files were modified! Diff: {diff_output}"
