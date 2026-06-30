import yfinance as yf
import pandas as pd
import numpy as np


def calculate_market_regime():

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

        delta = close.diff()

        gain = delta.clip(lower=0)

        loss = -delta.clip(upper=0)

        avg_gain = gain.ewm(
            com=13,
            adjust=False
        ).mean()

        avg_loss = loss.ewm(
            com=13,
            adjust=False
        ).mean()

        rs = avg_gain / np.where(
            avg_loss == 0,
            0.00001,
            avg_loss
        )

        df["RSI"] = 100 - (
            100 / (1 + rs)
        )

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

        # RSI Strength
        if rsi > 60:
            market_score += 30

        elif rsi > 50:
            market_score += 20

        elif rsi > 40:
            market_score += 10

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

        return {

            "market_regime": market_regime,

            "market_strength": market_strength,

            "market_score": market_score,

            "ihsg_price": round(price, 2),

            "ihsg_ema50": round(ema50, 2),

            "ihsg_ema200": round(ema200, 2),

            "ihsg_rsi": round(rsi, 2)
        }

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