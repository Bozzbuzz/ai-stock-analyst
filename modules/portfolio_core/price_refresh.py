"""
Live Price & Accrual Refresh Module (Task W12.3-2)
Refreshes market prices for Equity, Crypto, Forex, and accrued value for Fixed Income / Sukuk / Deposits.
File: modules/portfolio_core/price_refresh.py
"""

import time
import re
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List

from database.db import get_db_connection
from modules.portfolio_core.account import get_user_accounts
from modules.portfolio_core.asset import update_asset_price, get_latest_asset_price
from modules.portfolio_core.holdings_engine import update_account_holdings
from modules.transactions.models import get_account_transactions

logger = logging.getLogger("modules.portfolio_core.price_refresh")

_LAST_REFRESH_TIME: Dict[int, float] = {}


def refresh_portfolio_prices(
    user_id: int,
    force: bool = False,
    max_cache_age_seconds: int = 300,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Refreshes prices for all active assets in user's portfolio.
    Uses yfinance for EQUITY, CRYPTO, FOREX, and accrued calculation for DEPOSIT/SUKUK.
    Caches refresh per user_id unless force=True.
    """
    now = time.time()
    last_time = _LAST_REFRESH_TIME.get(user_id, 0.0)
    if not force and (now - last_time) < max_cache_age_seconds:
        logger.info(f"Price refresh for user_id={user_id} served from cache (age: {int(now - last_time)}s)")
        return {"status": "CACHED", "user_id": user_id, "age_seconds": int(now - last_time)}

    accounts = get_user_accounts(user_id, active_only=True, db_path=db_path)
    if not accounts:
        return {"status": "SUCCESS", "user_id": user_id, "updated_assets": 0}

    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    
    # Collect all unique active holdings for this user
    account_ids = [a["id"] for a in accounts]
    placeholders = ",".join(["?"] * len(account_ids))
    
    try:
        cursor.execute(
            f"""
            SELECT DISTINCT h.asset_id, ast.symbol, ast.name, ast.asset_class
            FROM holdings h
            JOIN assets ast ON h.asset_id = ast.id
            WHERE h.account_id IN ({placeholders}) AND h.quantity > 0
            """,
            account_ids
        )
        active_assets = [dict(r) for r in cursor.fetchall()]
    finally:
        conn.close()

    if not active_assets:
        _LAST_REFRESH_TIME[user_id] = now
        return {"status": "SUCCESS", "user_id": user_id, "updated_assets": 0}

    # Group assets by class
    yf_tickers: List[str] = []
    symbol_to_asset: Dict[str, Dict[str, Any]] = {}
    fixed_income_assets: List[Dict[str, Any]] = []

    for item in active_assets:
        symbol = item["symbol"]
        aclass = item["asset_class"].upper()

        if aclass in ["EQUITY", "CRYPTO"]:
            # Format ticker for yfinance if needed
            yf_symbol = symbol
            if aclass == "EQUITY" and "." not in symbol and symbol not in ["NVDA", "AAPL", "TSLA", "MSFT", "AMZN", "GOOG", "META"]:
                yf_symbol = f"{symbol}.JK"
            
            yf_tickers.append(yf_symbol)
            symbol_to_asset[yf_symbol] = item
            symbol_to_asset[symbol] = item
        elif aclass == "FOREX":
            yf_ticker = "USDIDR=X" if "USD" in symbol else symbol
            yf_tickers.append(yf_ticker)
            symbol_to_asset[yf_ticker] = item
            symbol_to_asset[symbol] = item
        elif aclass in ["DEPOSIT", "BOND"]:
            fixed_income_assets.append(item)

    updated_count = 0

    # 1. Fetch yfinance prices for Equity, Crypto, Forex
    if yf_tickers:
        prices_fetched = _fetch_yfinance_prices(yf_tickers)
        for ticker, price in prices_fetched.items():
            if price > 0:
                asset_info = symbol_to_asset.get(ticker)
                if asset_info:
                    update_asset_price(asset_info["asset_id"], price, source="yfinance_live", db_path=db_path)
                    updated_count += 1

    # 2. Calculate accrued prices for Fixed Income / Sukuk / Deposits
    for fi in fixed_income_assets:
        accrued_price = _calculate_accrued_price(fi["asset_id"], account_ids, db_path=db_path)
        if accrued_price > 0:
            update_asset_price(fi["asset_id"], accrued_price, source="accrual_engine", db_path=db_path)
            updated_count += 1

    # 3. Recalculate holdings PnL & values for user accounts
    for acc_id in account_ids:
        update_account_holdings(acc_id, db_path=db_path)

    _LAST_REFRESH_TIME[user_id] = now
    logger.info(f"Refreshed prices for user_id={user_id}: {updated_count} assets updated.")
    return {"status": "SUCCESS", "user_id": user_id, "updated_assets": updated_count}


def _fetch_yfinance_prices(tickers: List[str]) -> Dict[str, float]:
    """Helper to fetch latest closing prices for a list of tickers via yfinance."""
    prices: Dict[str, float] = {}
    if not tickers:
        return prices

    try:
        import yfinance as yf
        import pandas as pd
        unique_tickers = list(set(tickers))
        data_df = yf.download(unique_tickers, period="5d", progress=False)

        if not data_df.empty and "Close" in data_df:
            close_df = data_df["Close"]
            for t in unique_tickers:
                try:
                    c_series = None
                    if isinstance(close_df, pd.DataFrame) and t in close_df.columns:
                        c_series = close_df[t].dropna()
                    elif isinstance(close_df, pd.Series):
                        c_series = close_df.dropna()

                    if c_series is not None and not c_series.empty:
                        val = float(c_series.iloc[-1])
                        if val > 0 and not pd.isna(val):
                            prices[t] = round(val, 4)
                except Exception as e:
                    logger.warning(f"Error extracting price for {t}: {e}")

        # Fallback for missing tickers
        for t in unique_tickers:
            if t not in prices:
                try:
                    single_df = yf.download(t, period="5d", progress=False)
                    if not single_df.empty and "Close" in single_df:
                        c_series = single_df["Close"].dropna()
                        if not c_series.empty:
                            val = float(c_series.iloc[-1])
                            if val > 0 and not pd.isna(val):
                                prices[t] = round(val, 4)
                except Exception as ex:
                    logger.warning(f"Fallback download failed for {t}: {ex}")

    except Exception as ex:
        logger.error(f"yfinance download failed: {ex}")

    return prices


def _calculate_accrued_price(asset_id: int, account_ids: List[int], db_path: Optional[str] = None) -> float:
    """
    Calculates accrued unit price for fixed income assets (Sukuk, Bonds, Deposits) based on rate & days held.
    """
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        placeholders = ",".join(["?"] * len(account_ids))
        cursor.execute(
            f"""
            SELECT price, transaction_date, notes
            FROM transactions
            WHERE asset_id = ? AND account_id IN ({placeholders}) AND transaction_type = 'BUY'
            ORDER BY transaction_date ASC LIMIT 1
            """,
            [asset_id] + account_ids
        )
        row = cursor.fetchone()
        if not row:
            return get_latest_asset_price(asset_id, db_path=db_path)

        buy_price = float(row["price"])
        tx_date_str = str(row["transaction_date"])
        notes = str(row["notes"] or "")

        # Extract APY / Coupon rate from notes or default 4.2%
        rate = 4.2
        match = re.search(r'(?:Coupon|APY):\s*([\d.]+)', notes, re.IGNORECASE)
        if match:
            try:
                rate = float(match.group(1))
            except Exception:
                pass

        # Calculate days held
        try:
            buy_dt = datetime.strptime(tx_date_str[:10], "%Y-%m-%d")
            today = datetime.now()
            days_held = max((today - buy_dt).days, 0)
        except Exception:
            days_held = 0

        years_held = max(days_held / 365.0, 0.0)
        accrued_val = buy_price * (1.0 + (rate / 100.0) * years_held)
        return round(accrued_val, 2)
    except Exception as e:
        logger.error(f"Error calculating accrued price for asset {asset_id}: {e}")
        return get_latest_asset_price(asset_id, db_path=db_path)
    finally:
        conn.close()
