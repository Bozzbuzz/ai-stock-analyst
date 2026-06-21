import sys
import yfinance as yf

# =====================================
# INPUT
# =====================================

if len(sys.argv) < 2:
    print("Contoh:")
    print("python Scripts/ai_stock_analyst.py BBRI")
    sys.exit()

ticker_input = sys.argv[1].upper()
ticker = ticker_input + ".JK"

# =====================================
# FUNDAMENTAL
# =====================================

stock = yf.Ticker(ticker)
info = stock.info

per = info.get("trailingPE")
pbv = info.get("priceToBook")
roe = info.get("returnOnEquity")
debt = info.get("debtToEquity")
dividend = info.get("dividendYield")

# =====================================
# VALUE SCORE
# =====================================

value_score = 0

if per is not None:
    if per < 8:
        value_score += 20
    elif per < 12:
        value_score += 15
    elif per < 18:
        value_score += 10

if pbv is not None:
    if pbv < 1:
        value_score += 20
    elif pbv < 2:
        value_score += 15
    elif pbv < 3:
        value_score += 10

if roe is not None:

    roe_pct = roe * 100

    if roe_pct > 20:
        value_score += 25
    elif roe_pct > 15:
        value_score += 20
    elif roe_pct > 10:
        value_score += 15

if debt is not None:

    if debt < 50:
        value_score += 15
    elif debt < 100:
        value_score += 10

if dividend is not None:

    if dividend > 5:
        value_score += 20
    elif dividend > 3:
        value_score += 15
    elif dividend > 1:
        value_score += 10

# =====================================
# PRICE DATA
# =====================================

df = yf.download(
    ticker,
    period="1y",
    auto_adjust=True,
    progress=False
)

df.columns = df.columns.get_level_values(0)

close = df["Close"]

# =====================================
# EMA
# =====================================

df["EMA20"] = close.ewm(span=20).mean()
df["EMA50"] = close.ewm(span=50).mean()
df["EMA200"] = close.ewm(span=200).mean()

# =====================================
# RSI
# =====================================

delta = close.diff()

gain = delta.where(delta > 0, 0)
loss = -delta.where(delta < 0, 0)

avg_gain = gain.rolling(14).mean()
avg_loss = loss.rolling(14).mean()

rs = avg_gain / avg_loss

df["RSI"] = 100 - (100 / (1 + rs))

latest = df.iloc[-1]

price = float(latest["Close"])
ema20 = float(latest["EMA20"])
ema50 = float(latest["EMA50"])
ema200 = float(latest["EMA200"])
rsi = float(latest["RSI"])

# =====================================
# TECH SCORE
# =====================================

technical_score = 0

if price > ema20:
    technical_score += 25

if price > ema50:
    technical_score += 25

if price > ema200:
    technical_score += 25

if rsi > 60:
    technical_score += 25
elif rsi > 50:
    technical_score += 15
elif rsi > 40:
    technical_score += 10
elif rsi > 30:
    technical_score += 5

# =====================================
# DYNAMIC SUPPORT
# =====================================

support1 = round(min(ema20, price), 0)
support2 = round(min(ema50, ema20), 0)

# =====================================
# DYNAMIC RESISTANCE
# =====================================

recent_high = df["High"].tail(60).max()

resistance1 = round(max(ema20, price * 1.05), 0)
resistance2 = round(recent_high, 0)

# =====================================
# BUY ZONE
# =====================================

buy_low = round(support1 * 0.98, 0)
buy_high = round(support1 * 1.02, 0)

# =====================================
# STOP LOSS
# =====================================

stop_loss = round(support2 * 0.98, 0)

# =====================================
# TAKE PROFIT
# =====================================

tp1 = resistance1
tp2 = resistance2

# =====================================
# RISK REWARD
# =====================================

risk = abs(price - stop_loss)

reward = abs(tp1 - price)

if risk > 0:
    rr_ratio = round(reward / risk, 2)
else:
    rr_ratio = 0

# =====================================
# RISK SCORE
# =====================================

risk_score = 100

if rr_ratio < 1:
    risk_score -= 40
elif rr_ratio < 1.5:
    risk_score -= 20
elif rr_ratio < 2:
    risk_score -= 10

# =====================================
# FINAL SCORE
# =====================================

final_score = round(
    (value_score * 0.50)
    + (technical_score * 0.30)
    + (risk_score * 0.20)
)

# =====================================
# RECOMMENDATION
# =====================================

if final_score >= 80:
    recommendation = "STRONG BUY"
elif final_score >= 70:
    recommendation = "BUY"
elif final_score >= 60:
    recommendation = "ACCUMULATE"
elif final_score >= 50:
    recommendation = "HOLD"
else:
    recommendation = "WAIT"

# =====================================
# OUTPUT
# =====================================

print("=" * 70)
print("AI STOCK ANALYST V4")
print("=" * 70)

print()
print("SAHAM :", ticker_input)

print()
print("VALUE SCORE :", value_score)
print("TECH SCORE  :", technical_score)
print("RISK SCORE  :", risk_score)

print()
print("FINAL SCORE :", final_score)
print("RECOMMENDATION :", recommendation)

print()
print("CURRENT PRICE :", round(price,0))

print()
print("SUPPORT 1 :", support1)
print("SUPPORT 2 :", support2)

print()
print("RESISTANCE 1 :", resistance1)
print("RESISTANCE 2 :", resistance2)

print()
print("BUY ZONE :", buy_low, "-", buy_high)

print("STOP LOSS :", stop_loss)

print("TP1 :", tp1)
print("TP2 :", tp2)

print()
print("RISK REWARD :", "1 :", rr_ratio)

print()
print("=" * 70)