import sys
import yfinance as yf

# ==========================
# INPUT TICKER
# ==========================

if len(sys.argv) < 2:
    print("Contoh:")
    print("python Scripts/ai_stock_analyst.py BBRI")
    sys.exit()

ticker_input = sys.argv[1].upper()
ticker = ticker_input + ".JK"

# ==========================
# FUNDAMENTAL
# ==========================

stock = yf.Ticker(ticker)
info = stock.info

# ==========================
# PRICE DATA
# ==========================

df = yf.download(
    ticker,
    period="1y",
    auto_adjust=True,
    progress=False
)

df.columns = df.columns.get_level_values(0)

close = df["Close"]

# ==========================
# EMA
# ==========================

df["EMA20"] = close.ewm(span=20).mean()
df["EMA50"] = close.ewm(span=50).mean()
df["EMA200"] = close.ewm(span=200).mean()

# ==========================
# RSI
# ==========================

delta = close.diff()

gain = delta.where(delta > 0, 0)
loss = -delta.where(delta < 0, 0)

avg_gain = gain.rolling(14).mean()
avg_loss = loss.rolling(14).mean()

rs = avg_gain / avg_loss

df["RSI"] = 100 - (100 / (1 + rs))

# ==========================
# TRADING LEVEL
# ==========================

support = df["Low"].tail(20).min()
resistance = df["High"].tail(20).max()

buy_low = round(support, 0)
buy_high = round(support * 1.03, 0)

tp1 = round(resistance * 0.98, 0)
tp2 = round(resistance * 1.05, 0)

stop_loss = round(support * 0.97, 0)

# ==========================
# LATEST DATA
# ==========================

latest = df.iloc[-1]

price = round(float(latest["Close"]), 0)
rsi = round(float(latest["RSI"]), 2)

ema20 = round(float(latest["EMA20"]), 0)
ema50 = round(float(latest["EMA50"]), 0)
ema200 = round(float(latest["EMA200"]), 0)

# ==========================
# TREND
# ==========================

if price > ema20:
    trend = "BULLISH"
else:
    trend = "BEARISH"

# ==========================
# OUTPUT
# ==========================

print("=" * 60)
print("AI STOCK ANALYST V1")
print("=" * 60)

print()
print("SAHAM :", ticker_input)

print()
print("FUNDAMENTAL")
print("-" * 60)

print("Harga Saat Ini :", price)
print("PER            :", info.get("trailingPE"))
print("PBV            :", info.get("priceToBook"))
print("Market Cap     :", info.get("marketCap"))

print()
print("TECHNICAL")
print("-" * 60)

print("RSI            :", rsi)
print("EMA20          :", ema20)
print("EMA50          :", ema50)
print("EMA200         :", ema200)

print("Trend          :", trend)

print()
print("SWING TRADING")
print("-" * 60)

print("Support        :", support)
print("Resistance     :", resistance)

print("Buy Area       :", buy_low, "-", buy_high)

print("Take Profit 1  :", tp1)
print("Take Profit 2  :", tp2)

print("Stop Loss      :", stop_loss)

print()
print("=" * 60)