import yfinance as yf
import pandas as pd
import numpy as np
from modules.utils import calculate_rsi_wilder
import time

_cache_data = None
_cache_time = 0

def calculate_market_regime(force_refresh=False):
    global _cache_data, _cache_time
    if not force_refresh and _cache_data is not None and (time.time() - _cache_time) < 3600:
        return _cache_data

    try:

        # =====================================
        # DOWNLOAD IHSG
        # =====================================

        ticker = "^JKSE"

        df = yf.download(
            ticker,
            period="1y",
            auto_adjust=True,
            progress=False
        )

        if df.empty:

            return {
                "market_regime": "UNKNOWN",
                "market_strength": "UNKNOWN",
                "market_score": 50,
                "ihsg_price": 0,
                "ihsg_ema50": 0,
                "ihsg_ema200": 0,
                "ihsg_rsi": 0
            }

        # =====================================
        # MULTI INDEX PROTECTION
        # =====================================

        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        close = df["Close"]

        # =====================================
        # EMA
        # =====================================

        df["EMA50"] = close.ewm(
            span=50,
            adjust=False
        ).mean()

        df["EMA200"] = close.ewm(
            span=200,
            adjust=False
        ).mean()

        # =====================================
        # RSI (WILDER)
        # =====================================

        df["RSI"] = calculate_rsi_wilder(close)

        # =====================================
        # LATEST DATA
        # =====================================

        latest = df.iloc[-1]

        price = float(latest["Close"])

        ema50 = float(latest["EMA50"])

        ema200 = float(latest["EMA200"])

        rsi = float(latest["RSI"])

        # =====================================
        # MARKET SCORE
        # =====================================

        market_score = 0

        # Harga di atas EMA50
        if price > ema50:
            market_score += 25

        # Harga di atas EMA200
        if price > ema200:
            market_score += 25

        # Golden Cross Confirmation
        if ema50 > ema200:
            market_score += 20

        # RSI Strength (disesuaikan agar Bull Market bisa tercapai saat RSI 50-60)
        if rsi > 60:
            market_score += 30

        elif rsi > 50:
            market_score += 25  # Dinaikkan dari 20 agar total bisa >= 80

        elif rsi > 40:
            market_score += 15  # Dinaikkan dari 10

        elif rsi > 30:
            market_score += 5

        # =====================================
        # MARKET REGIME
        # =====================================

        if market_score >= 80:

            market_regime = "BULL MARKET"

        elif market_score >= 50:

            market_regime = "SIDEWAYS / RECOVERY"

        else:

            market_regime = "BEAR MARKET"

        # =====================================
        # MARKET STRENGTH
        # =====================================

        if market_score >= 90:

            market_strength = "VERY STRONG"

        elif market_score >= 75:

            market_strength = "STRONG"

        elif market_score >= 50:

            market_strength = "MODERATE"

        else:

            market_strength = "WEAK"

        # =====================================
        # RETURN
        # =====================================

        result = {
            "market_regime": market_regime,
            "market_strength": market_strength,
            "market_score": market_score,
            "ihsg_price": round(price, 2),
            "ihsg_ema50": round(ema50, 2),
            "ihsg_ema200": round(ema200, 2),
            "ihsg_rsi": round(rsi, 2)
        }
        
        _cache_data = result
        _cache_time = time.time()
        
        return result

    except Exception as e:

        return {

            "market_regime": "ERROR",

            "market_strength": "UNKNOWN",

            "market_score": 50,

            "ihsg_price": 0,

            "ihsg_ema50": 0,

            "ihsg_ema200": 0,

            "ihsg_rsi": 0,

            "error": str(e)
        }