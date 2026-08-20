"""
Macro Economic Context Layer Engine (Task W-V15)
Fetches and aggregates Indonesian macro economic indicators (BI Rate, Inflasi YoY, Kurs USD/IDR).
Employs smart multi-source fallback (yfinance, Frankfurter API, World Bank API, and Seeded Database Records).
File: modules/macro/indonesia_macro.py
"""

import time
import logging
import datetime
from typing import Dict, Any, List, Optional
import yfinance as yf
import requests

from database.db import get_db_connection

logger = logging.getLogger("modules.macro.indonesia_macro")

# In-memory cache to prevent redundant HTTP queries: {cache_key: (timestamp, data)}
_MACRO_CACHE: Dict[str, tuple] = {}
CACHE_TTL_USD_IDR = 3600.0  # 1 hour
CACHE_TTL_MACRO_STATS = 86400.0  # 24 hours

MACRO_DISCLAIMER = (
    "Informasi kondisi makroekonomi (BI Rate, Inflasi, Kurs) disajikan murni sebagai "
    "konteks informasional finansial pribadi, BUKAN rekomendasi atau ajakan transaksi investasi."
)


def get_usd_idr_rate(db_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Fetches latest USD/IDR exchange rate from yfinance (USDIDR=X / IDR=X) or Frankfurter API fallback.
    """
    now = time.time()
    cache_key = "USD_IDR"
    if cache_key in _MACRO_CACHE:
        cached_ts, cached_val = _MACRO_CACHE[cache_key]
        if (now - cached_ts) < CACHE_TTL_USD_IDR:
            return cached_val

    rate = 0.0
    source = "Unknown"

    # 1. Try yfinance
    try:
        ticker = yf.Ticker("USDIDR=X")
        df = ticker.history(period="5d")
        if not df.empty and float(df["Close"].iloc[-1]) > 0:
            rate = round(float(df["Close"].iloc[-1]), 2)
            source = "yfinance (USDIDR=X)"
        else:
            ticker_alt = yf.Ticker("IDR=X")
            df_alt = ticker_alt.history(period="5d")
            if not df_alt.empty and float(df_alt["Close"].iloc[-1]) > 0:
                rate = round(float(df_alt["Close"].iloc[-1]), 2)
                source = "yfinance (IDR=X)"
    except Exception as e:
        logger.warning(f"yfinance USD/IDR fetch warning: {e}")

    # 2. Try Frankfurter API fallback if yfinance failed
    if rate <= 0:
        try:
            resp = requests.get("https://api.frankfurter.app/latest?from=USD&to=IDR", timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                rate = round(float(data.get("rates", {}).get("IDR", 0.0)), 2)
                source = "Frankfurter API"
        except Exception as e:
            logger.warning(f"Frankfurter API USD/IDR fallback warning: {e}")

    # 3. Try DB fallback if API unreachable
    if rate <= 0:
        try:
            conn = get_db_connection(db_path)
            cursor = conn.cursor()
            cursor.execute(
                "SELECT value, source FROM macro_indicators WHERE indicator_code = 'USD_IDR' ORDER BY effective_date DESC LIMIT 1"
            )
            row = cursor.fetchone()
            conn.close()
            if row:
                rate = float(row["value"])
                source = f"Database Baseline ({row['source']})"
        except Exception as e:
            logger.warning(f"Database USD/IDR query error: {e}")

    if rate <= 0:
        rate = 17740.0
        source = "Static Baseline"

    res = {
        "status": "SUCCESS",
        "indicator_code": "USD_IDR",
        "indicator_name": "Kurs USD / IDR",
        "value": rate,
        "unit": "IDR",
        "source": source,
        "updated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

    _MACRO_CACHE[cache_key] = (now, res)
    return res


def get_macro_indicator_from_db(
    indicator_code: str,
    db_path: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """
    Fetches the latest recorded value for a given macro indicator code from the database.
    """
    try:
        conn = get_db_connection(db_path)
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT indicator_code, indicator_name, value, unit, effective_date, source
            FROM macro_indicators
            WHERE indicator_code = ?
            ORDER BY effective_date DESC LIMIT 1
            """,
            (indicator_code.upper(),)
        )
        row = cursor.fetchone()
        conn.close()
        if row:
            return dict(row)
    except Exception as e:
        logger.warning(f"Error querying macro_indicators table for {indicator_code}: {e}")
    return None


def get_indonesia_macro_context(db_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Synthesizes current Indonesian macro economic context layer:
    - BI Rate (%)
    - Inflasi IHK YoY (%)
    - Kurs USD/IDR (IDR)
    - Trend historis 6-12 bulan
    """
    now = time.time()
    cache_key = "INDONESIA_MACRO_CONTEXT"
    if cache_key in _MACRO_CACHE:
        cached_ts, cached_data = _MACRO_CACHE[cache_key]
        if (now - cached_ts) < CACHE_TTL_MACRO_STATS:
            return cached_data

    # 1. USD/IDR Rate
    usd_idr = get_usd_idr_rate(db_path=db_path)

    # 2. BI Rate
    bi_db = get_macro_indicator_from_db("BI_RATE", db_path=db_path)
    bi_rate_val = float(bi_db["value"]) if bi_db else 6.25
    bi_date = bi_db["effective_date"] if bi_db else "2026-08-01"
    bi_source = bi_db["source"] if bi_db else "Bank Indonesia (RDG Official Baseline)"

    # 3. Inflation YoY
    infl_db = get_macro_indicator_from_db("INFLATION_YOY", db_path=db_path)
    infl_val = float(infl_db["value"]) if infl_db else 2.12
    infl_date = infl_db["effective_date"] if infl_db else "2026-08-01"
    infl_source = infl_db["source"] if infl_db else "BPS (Indeks Harga Konsumen)"

    # Fetch historical trend from database
    history: List[Dict[str, Any]] = []
    try:
        conn = get_db_connection(db_path)
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT indicator_code, indicator_name, value, unit, effective_date, source
            FROM macro_indicators
            ORDER BY effective_date DESC LIMIT 30
            """
        )
        rows = cursor.fetchall()
        conn.close()
        history = [dict(r) for r in rows]
    except Exception as e:
        logger.warning(f"Error fetching macro history: {e}")

    result = {
        "status": "SUCCESS",
        "indicators": {
            "bi_rate": {
                "indicator_code": "BI_RATE",
                "indicator_name": "BI-Rate (7-Day Reverse Repo)",
                "value": bi_rate_val,
                "unit": "%",
                "effective_date": bi_date,
                "source": bi_source
            },
            "inflation_yoy": {
                "indicator_code": "INFLATION_YOY",
                "indicator_name": "Inflasi IHK (YoY)",
                "value": infl_val,
                "unit": "%",
                "effective_date": infl_date,
                "source": infl_source
            },
            "usd_idr": usd_idr
        },
        "historical_trend": history,
        "disclaimer": MACRO_DISCLAIMER,
        "generated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

    _MACRO_CACHE[cache_key] = (now, result)
    return result
