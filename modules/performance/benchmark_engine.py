"""
Market Benchmark Data Foundation Engine (Task W-V31)
File: modules/performance/benchmark_engine.py

Provides market benchmark tracking, storage, daily return calculation,
and historical series retrieval for wealth benchmarking (IHSG, S&P 500, Gold, USD/IDR, SBN).
"""

import math
import logging
from datetime import datetime, date, timedelta
from typing import Optional, Dict, Any, List, Tuple
import sqlite3

from database.db import get_db_connection

logger = logging.getLogger("modules.performance.benchmark_engine")

# Canonical benchmark registry for Indonesian wealth portfolios
BENCHMARK_REGISTRY: Dict[str, Dict[str, Any]] = {
    "^JKSE": {
        "symbol": "^JKSE",
        "name": "IHSG (IDX Composite)",
        "asset_class": "EQUITY",
        "description": "Indeks Harga Saham Gabungan - Acuan utama pasar modal Indonesia",
        "currency": "IDR",
        "base_price": 7250.0,
        "annual_return_est": 0.085
    },
    "^GSPC": {
        "symbol": "^GSPC",
        "name": "S&P 500",
        "asset_class": "EQUITY",
        "description": "Standard & Poor's 500 - Acuan pasar saham global / Amerika Serikat",
        "currency": "USD",
        "base_price": 5450.0,
        "annual_return_est": 0.105
    },
    "GC=F": {
        "symbol": "GC=F",
        "name": "Gold (Emas Dunia)",
        "asset_class": "COMMODITY",
        "description": "Emas Berjangka (Comex) - Acuan komoditas lindung nilai / safe haven",
        "currency": "USD",
        "base_price": 2400.0,
        "annual_return_est": 0.065
    },
    "USDIDR=X": {
        "symbol": "USDIDR=X",
        "name": "Kurs USD / IDR",
        "asset_class": "FOREX",
        "description": "Nilai Tukar Dolar AS terhadap Rupiah Indonesia",
        "currency": "IDR",
        "base_price": 16250.0,
        "annual_return_est": 0.030
    },
    "BES_IND": {
        "symbol": "BES_IND",
        "name": "Obligasi Negara 5Y (FR/ORI Benchmark)",
        "asset_class": "FIXED_INCOME",
        "description": "Surat Berharga Negara (SBN) Tenor 5 Tahun - Acuan yield fixed income",
        "currency": "IDR",
        "base_price": 100.0,
        "annual_return_est": 0.065
    }
}


def get_available_benchmarks() -> List[Dict[str, Any]]:
    """Returns metadata list of all configured benchmark indices."""
    return list(BENCHMARK_REGISTRY.values())


def calculate_daily_returns(price_series: List[Tuple[str, float]]) -> List[Dict[str, Any]]:
    """
    Calculates daily percentage return from a chronologically sorted sequence of (date_str, price).
    Formula: ((Price_t - Price_{t-1}) / Price_{t-1}) * 100.
    Day 0 return is 0.0%.

    Args:
        price_series: List of (date_str, price) tuples sorted ascending by date.

    Returns:
        List of dicts with keys: date, price, return_pct
    """
    if not price_series:
        return []

    results = []
    prev_price = None

    for date_str, price in price_series:
        p = float(price)
        if prev_price is None or prev_price <= 0:
            ret_pct = 0.0
        else:
            ret_pct = round(((p - prev_price) / prev_price) * 100.0, 4)

        results.append({
            "date": date_str,
            "price": round(p, 4),
            "return_pct": ret_pct
        })
        prev_price = p

    return results


def _generate_synthetic_benchmark_history(
    symbol: str,
    days: int = 365,
    end_date: Optional[date] = None
) -> List[Tuple[str, float]]:
    """
    Generates realistic, deterministic historical daily prices for benchmark baseline seeding.
    Uses deterministic sinusoidal + drift formula so test results are completely reproducible.
    """
    meta = BENCHMARK_REGISTRY.get(symbol, {
        "base_price": 100.0,
        "annual_return_est": 0.07
    })
    base_price = meta.get("base_price", 100.0)
    annual_return = meta.get("annual_return_est", 0.07)
    daily_drift = annual_return / 252.0

    target_end = end_date or date(2026, 9, 20)
    series = []

    # Generate sequence going back `days` business/calendar days
    for i in range(days, -1, -1):
        d = target_end - timedelta(days=i)
        # Skip weekends for realism
        if d.weekday() >= 5:
            continue

        # Deterministic variation using sin waves + drift
        step = days - i
        wave = 0.015 * math.sin(step * 0.1) + 0.008 * math.sin(step * 0.03)
        cum_growth = (1.0 + daily_drift) ** step
        price = base_price * cum_growth * (1.0 + wave)
        series.append((d.isoformat(), max(round(price, 4), 0.01)))

    return series


def seed_default_benchmarks(db_path: Optional[str] = None, force: bool = False) -> int:
    """
    Seeds baseline benchmark history into the SQLite database.
    Idempotent by default: skips if records already exist unless force=True.

    Returns:
        Number of total records seeded.
    """
    conn = get_db_connection(db_path)
    cursor = conn.cursor()

    try:
        if not force:
            cursor.execute("SELECT COUNT(*) FROM benchmarks")
            count = cursor.fetchone()[0]
            if count > 0:
                logger.debug(f"Benchmarks table already populated ({count} records). Skipping seeding.")
                return count

        total_inserted = 0

        for symbol, meta in BENCHMARK_REGISTRY.items():
            raw_series = _generate_synthetic_benchmark_history(symbol, days=365)
            calculated_series = calculate_daily_returns(raw_series)

            for item in calculated_series:
                cursor.execute("""
                    INSERT OR REPLACE INTO benchmarks
                    (symbol, name, asset_class, date, price, return_pct)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    symbol,
                    meta["name"],
                    meta["asset_class"],
                    item["date"],
                    item["price"],
                    item["return_pct"]
                ))
                total_inserted += 1

        conn.commit()
        logger.info(f"Successfully seeded {total_inserted} benchmark records across {len(BENCHMARK_REGISTRY)} indices.")
        return total_inserted

    except Exception as e:
        conn.rollback()
        logger.error(f"Error seeding default benchmarks: {e}")
        return 0
    finally:
        conn.close()


def fetch_and_store_benchmark_data(
    symbol: str,
    period: str = "1y",
    db_path: Optional[str] = None
) -> int:
    """
    Fetches real market historical data for a benchmark via yfinance and stores into database.
    Gracefully falls back to synthetic deterministic data if network fails or yfinance times out.

    Args:
        symbol: Benchmark ticker, e.g. "^JKSE", "^GSPC", "GC=F", "USDIDR=X"
        period: yfinance period string ("1mo", "3mo", "6mo", "1y", "2y")
        db_path: SQLite DB path

    Returns:
        Number of records inserted/updated.
    """
    meta = BENCHMARK_REGISTRY.get(symbol)
    if not meta:
        raise ValueError(f"Unknown benchmark symbol: {symbol}. Supported: {list(BENCHMARK_REGISTRY.keys())}")

    price_series: List[Tuple[str, float]] = []

    # For fixed-income BES_IND or when offline, use synthetic benchmark directly
    if symbol == "BES_IND":
        price_series = _generate_synthetic_benchmark_history(symbol, days=365)
    else:
        try:
            import yfinance as yf
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period=period, timeout=5)

            if hist is not None and not hist.empty:
                for idx, row in hist.iterrows():
                    d_str = idx.strftime("%Y-%m-%d") if hasattr(idx, "strftime") else str(idx)[:10]
                    close_val = float(row.get("Close", 0.0))
                    if close_val > 0:
                        price_series.append((d_str, close_val))

            if not price_series:
                logger.warning(f"No yfinance records for {symbol}; using baseline synthetic data.")
                price_series = _generate_synthetic_benchmark_history(symbol, days=365)

        except Exception as e:
            logger.warning(f"Failed to fetch live yfinance data for {symbol} ({e}); using baseline fallback.")
            price_series = _generate_synthetic_benchmark_history(symbol, days=365)

    calculated = calculate_daily_returns(price_series)
    conn = get_db_connection(db_path)
    cursor = conn.cursor()

    inserted_count = 0
    try:
        for item in calculated:
            cursor.execute("""
                INSERT OR REPLACE INTO benchmarks
                (symbol, name, asset_class, date, price, return_pct)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                symbol,
                meta["name"],
                meta["asset_class"],
                item["date"],
                item["price"],
                item["return_pct"]
            ))
            inserted_count += 1
        conn.commit()
    except Exception as ex:
        conn.rollback()
        logger.error(f"Failed to store benchmark data for {symbol}: {ex}")
        raise ex
    finally:
        conn.close()

    return inserted_count


def _convert_period_to_days(period_str: str) -> int:
    """Converts standard period strings ('1M', '3M', '6M', 'YTD', '1Y', '3Y', 'ALL') to days."""
    p = (period_str or "1Y").upper().strip()
    if p == "1M":
        return 30
    elif p == "3M":
        return 90
    elif p == "6M":
        return 180
    elif p == "YTD":
        today = date.today()
        start_of_year = date(today.year, 1, 1)
        return max(1, (today - start_of_year).days)
    elif p == "1Y":
        return 365
    elif p == "3Y":
        return 1095
    elif p == "ALL":
        return 3650
    return 365


def get_benchmark_series(
    symbol: str,
    period: str = "1Y",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Retrieves historical benchmark return series and summary performance metrics.

    Args:
        symbol: Benchmark ticker symbol
        period: "1M", "3M", "6M", "YTD", "1Y", "3Y", "ALL" (overridden if start_date provided)
        start_date: ISO date YYYY-MM-DD
        end_date: ISO date YYYY-MM-DD
        db_path: SQLite DB path

    Returns:
        Dict containing:
            - symbol, name, asset_class, currency
            - start_date, end_date
            - start_price, latest_price
            - cumulative_return_pct
            - annualized_return_pct
            - volatility_annualized_pct
            - max_drawdown_pct
            - data: List of {date, price, return_pct}
    """
    if symbol not in BENCHMARK_REGISTRY:
        raise ValueError(f"Unknown benchmark: {symbol}. Available: {list(BENCHMARK_REGISTRY.keys())}")

    meta = BENCHMARK_REGISTRY[symbol]

    # Calculate date range
    if not start_date:
        days = _convert_period_to_days(period)
        if period.upper() == "YTD":
            target_start = date(date.today().year, 1, 1).isoformat()
        else:
            target_start = (date.today() - timedelta(days=days)).isoformat()
    else:
        target_start = start_date

    target_end = end_date or date.today().isoformat()

    conn = get_db_connection(db_path)
    cursor = conn.cursor()

    try:
        # Check if table has data for this symbol; auto-seed if empty
        cursor.execute("SELECT COUNT(*) FROM benchmarks WHERE symbol = ?", (symbol,))
        if cursor.fetchone()[0] == 0:
            seed_default_benchmarks(db_path=db_path)

        cursor.execute("""
            SELECT date, price, return_pct
            FROM benchmarks
            WHERE symbol = ? AND date >= ? AND date <= ?
            ORDER BY date ASC
        """, (symbol, target_start, target_end))

        rows = cursor.fetchall()

        # If still empty (e.g. date range is outside stored dates), fetch all available
        if not rows:
            cursor.execute("""
                SELECT date, price, return_pct
                FROM benchmarks
                WHERE symbol = ?
                ORDER BY date ASC
            """, (symbol,))
            rows = cursor.fetchall()

        data_points = []
        prices = []
        daily_returns = []

        for row in rows:
            p = float(row["price"])
            r = float(row["return_pct"])
            prices.append(p)
            daily_returns.append(r)
            data_points.append({
                "date": row["date"],
                "price": p,
                "return_pct": r
            })

        if not data_points:
            return {
                "symbol": symbol,
                "name": meta["name"],
                "asset_class": meta["asset_class"],
                "currency": meta["currency"],
                "start_date": target_start,
                "end_date": target_end,
                "start_price": 0.0,
                "latest_price": 0.0,
                "cumulative_return_pct": 0.0,
                "annualized_return_pct": 0.0,
                "volatility_annualized_pct": 0.0,
                "max_drawdown_pct": 0.0,
                "data": []
            }

        start_price = prices[0]
        latest_price = prices[-1]

        # Cumulative Return
        if start_price > 0:
            cumulative_ret_pct = round(((latest_price - start_price) / start_price) * 100.0, 2)
        else:
            cumulative_ret_pct = 0.0

        # Annualized Return & Volatility
        n_days = len(prices)
        if n_days > 1:
            years = max(n_days / 252.0, 0.01)
            # Compound Annual Growth Rate (CAGR)
            if latest_price > 0 and start_price > 0:
                ann_ret = ((latest_price / start_price) ** (1.0 / years) - 1.0) * 100.0
            else:
                ann_ret = cumulative_ret_pct / years
            annualized_ret_pct = round(ann_ret, 2)

            # Volatility (Standard Deviation of daily returns * sqrt(252))
            mean_ret = sum(daily_returns) / n_days
            variance = sum((x - mean_ret) ** 2 for x in daily_returns) / (n_days - 1)
            daily_std = math.sqrt(variance)
            volatility_annualized_pct = round(daily_std * math.sqrt(252.0), 2)
        else:
            annualized_ret_pct = cumulative_ret_pct
            volatility_annualized_pct = 0.0

        # Max Drawdown
        peak = prices[0]
        max_dd = 0.0
        for p in prices:
            if p > peak:
                peak = p
            dd = ((p - peak) / peak) * 100.0 if peak > 0 else 0.0
            if dd < max_dd:
                max_dd = dd
        max_drawdown_pct = round(max_dd, 2)

        return {
            "symbol": symbol,
            "name": meta["name"],
            "asset_class": meta["asset_class"],
            "currency": meta["currency"],
            "start_date": data_points[0]["date"],
            "end_date": data_points[-1]["date"],
            "start_price": round(start_price, 2),
            "latest_price": round(latest_price, 2),
            "cumulative_return_pct": cumulative_ret_pct,
            "annualized_return_pct": annualized_ret_pct,
            "volatility_annualized_pct": volatility_annualized_pct,
            "max_drawdown_pct": max_drawdown_pct,
            "data_count": len(data_points),
            "data": data_points
        }

    finally:
        conn.close()


def get_benchmark_performance_summary(
    period: str = "1Y",
    db_path: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Returns high-level summary cards for all configured benchmark indices.
    """
    summaries = []
    for symbol in BENCHMARK_REGISTRY.keys():
        try:
            series = get_benchmark_series(symbol, period=period, db_path=db_path)
            summaries.append({
                "symbol": series["symbol"],
                "name": series["name"],
                "asset_class": series["asset_class"],
                "currency": series["currency"],
                "latest_price": series["latest_price"],
                "cumulative_return_pct": series["cumulative_return_pct"],
                "annualized_return_pct": series["annualized_return_pct"],
                "volatility_annualized_pct": series["volatility_annualized_pct"],
                "max_drawdown_pct": series["max_drawdown_pct"]
            })
        except Exception as e:
            logger.error(f"Error computing summary for {symbol}: {e}")

    return summaries
