import pandas as pd
import numpy as np


def calculate_technical(df):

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
        .rolling(20)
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

    if rsi > 60:
        rsi_score = 20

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

    if volume > volume_ma20:
        volume_score = 25

    technical_score = (
        ema_score
        + rsi_score
        + macd_score
        + volume_score
    )

    # =====================================
    # TREND
    # =====================================

    if price > ema20 and price > ema50:
        trend = "BULLISH"

    elif price > ema20:
        trend = "RECOVERY"

    else:
        trend = "BEARISH"

    return {
        "price": round(price, 0),
        "ema20": round(ema20, 0),
        "ema50": round(ema50, 0),
        "ema200": round(ema200, 0),
        "rsi": round(rsi, 2),
        "macd": round(macd, 2),
        "macd_signal": round(macd_signal, 2),
        "macd_hist": round(macd_hist, 2),
        "volume": int(volume),
        "volume_ma20": int(volume_ma20),
        "technical_score": technical_score,
        "trend": trend,
        "ema_score": ema_score,
        "rsi_score": rsi_score,
        "macd_score": macd_score,
        "volume_score": volume_score
    }