import pandas as pd
import numpy as np
from modules.utils import calculate_rsi_wilder
from providers import TechnicalResult


def calculate_technical(df):
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    close = df["Close"]

    # =====================================
    # EMA
    # =====================================

    df["EMA20"] = close.ewm(
        span=20,
        adjust=False
    ).mean()

    df["EMA50"] = close.ewm(
        span=50,
        adjust=False
    ).mean()

    df["EMA200"] = close.ewm(
        span=200,
        adjust=False
    ).mean()

    # =====================================
    # RSI (Wilder)
    # =====================================

    df["RSI"] = calculate_rsi_wilder(close)

    # =====================================
    # MACD
    # =====================================

    ema12 = close.ewm(
        span=12,
        adjust=False
    ).mean()

    ema26 = close.ewm(
        span=26,
        adjust=False
    ).mean()

    df["MACD"] = ema12 - ema26

    df["MACD_SIGNAL"] = (
        df["MACD"]
        .ewm(span=9, adjust=False)
        .mean()
    )

    df["MACD_HIST"] = (
        df["MACD"]
        - df["MACD_SIGNAL"]
    )

    # =====================================
    # VOLUME ANALYSIS
    # =====================================

    df["VOL_MA20"] = (
        df["Volume"]
        .rolling(20, min_periods=1)
        .mean()
    )

    latest = df.iloc[-1]

    price = float(latest["Close"])

    ema20 = float(latest["EMA20"])
    ema50 = float(latest["EMA50"])
    ema200 = float(latest["EMA200"])

    rsi = float(latest["RSI"])

    macd = float(latest["MACD"])
    macd_signal = float(latest["MACD_SIGNAL"])
    macd_hist = float(latest["MACD_HIST"])

    volume = float(latest["Volume"])
    volume_ma20 = float(latest["VOL_MA20"])

    # =====================================
    # SCORING
    # =====================================

    ema_score = 0

    if price > ema20:
        ema_score += 10

    if price > ema50:
        ema_score += 10

    if price > ema200:
        ema_score += 10

    rsi_score = 0

    if rsi > 80:
        rsi_score = 5    # Overbought ekstrem - penalti

    elif rsi > 70:
        rsi_score = 10   # Overbought - hati-hati

    elif rsi > 60:
        rsi_score = 20   # Momentum kuat

    elif rsi > 50:
        rsi_score = 15

    elif rsi > 40:
        rsi_score = 10

    elif rsi > 30:
        rsi_score = 5

    macd_score = 0

    if macd > macd_signal:
        macd_score = 25

    volume_score = 0

    # Cek arah pergerakan harga untuk menilai kualitas volume
    if len(df) >= 2:
        close_change = float(df["Close"].iloc[-1]) - float(df["Close"].iloc[-2])
    else:
        close_change = 0

    if volume > volume_ma20:
        if close_change >= 0:
            volume_score = 25  # Volume akumulasi (harga naik)
        else:
            volume_score = 5   # Volume distribusi (harga turun)

    # =====================================
    # PRICE MOMENTUM SCORE (30-day return)
    # =====================================
    lookback_days = min(22, len(df))
    if lookback_days > 1:
        price_30d_ago = float(df["Close"].iloc[-lookback_days])
        recent_return_30d = ((price - price_30d_ago) / price_30d_ago) * 100.0 if price_30d_ago > 0 else 0.0
    else:
        recent_return_30d = 0.0

    momentum_adj = 0
    if recent_return_30d > 10:
        momentum_adj = 10  # Momentum boost
    elif recent_return_30d < -10:
        momentum_adj = -15  # Caution penalty

    technical_score = (
        ema_score
        + rsi_score
        + macd_score
        + volume_score
        + momentum_adj
    )
    # Cap technical score between 0 and 100
    technical_score = min(100, max(0, technical_score))

    # =====================================
    # TREND (With Sideways / Consolidation Detection)
    # =====================================

    if abs(price - ema20) / ema20 < 0.015 and abs(ema20 - ema50) / ema50 < 0.02:
        trend = "SIDEWAYS"
    elif price > ema20 and price > ema50:
        trend = "BULLISH"
    elif price > ema20:
        trend = "RECOVERY"
    else:
        trend = "BEARISH"

    return TechnicalResult(
        price=round(price, 0),
        ema20=round(ema20, 0),
        ema50=round(ema50, 0),
        ema200=round(ema200, 0),
        rsi=round(rsi, 2),
        macd=round(macd, 2),
        macd_signal=round(macd_signal, 2),
        macd_hist=round(macd_hist, 2),
        volume=int(volume),
        volume_ma20=int(volume_ma20),
        technical_score=technical_score,
        recent_return_30d=round(recent_return_30d, 2),
        trend=trend,
        ema_score=ema_score,
        rsi_score=rsi_score,
        macd_score=macd_score,
        volume_score=volume_score
    )