import yfinance as yf
import pandas as pd

ticker = "BBRI.JK"

df = yf.download(
    ticker,
    period="1y",
    auto_adjust=True,
    progress=False
)

# Mengubah MultiIndex menjadi kolom biasa
df.columns = df.columns.get_level_values(0)

close = df["Close"]

# EMA
df["EMA20"] = close.ewm(span=20).mean()
df["EMA50"] = close.ewm(span=50).mean()
df["EMA200"] = close.ewm(span=200).mean()

# RSI
delta = close.diff()

gain = delta.where(delta > 0, 0)
loss = -delta.where(delta < 0, 0)

avg_gain = gain.rolling(14).mean()
avg_loss = loss.rolling(14).mean()

rs = avg_gain / avg_loss.replace(0, 1e-10)

df["RSI"] = 100 - (100 / (1 + rs))

latest = df.iloc[-1]

close_price = latest["Close"]
ema20 = latest["EMA20"]
ema50 = latest["EMA50"]
ema200 = latest["EMA200"]
rsi = latest["RSI"]

print("=" * 50)
print("TECHNICAL ANALYSIS")
print("=" * 50)

print("Ticker      :", ticker)
print("Close Price :", round(close_price, 2))
print("RSI         :", round(rsi, 2))
print("EMA20       :", round(ema20, 2))
print("EMA50       :", round(ema50, 2))
print("EMA200      :", round(ema200, 2))

if close_price > ema20:
    trend = "Bullish"
else:
    trend = "Bearish"

print("Trend       :", trend)

print("=" * 50)