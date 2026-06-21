import yfinance as yf
import sys

if len(sys.argv) < 2:
    print("Contoh:")
    print("python Scripts/value_score.py BBRI")
    sys.exit()

ticker = sys.argv[1].upper() + ".JK"

stock = yf.Ticker(ticker)

info = stock.info

per = info.get("trailingPE")
pbv = info.get("priceToBook")
roe = info.get("returnOnEquity")
debt_to_equity = info.get("debtToEquity")
dividend_yield = info.get("dividendYield")
score = 0

# PER Score
if per is not None:
    if per < 10:
        score += 40
    elif per < 15:
        score += 30
    elif per < 20:
        score += 20
    else:
        score += 10

# PBV Score
if pbv is not None:
    if pbv < 1:
        score += 40
    elif pbv < 2:
        score += 30
    elif pbv < 3:
        score += 20
    else:
        score += 10

# Bonus
score += 20

print("=" * 50)
print("VALUE INVESTING SCORE")
print("=" * 50)

print("Ticker :", ticker)

print("PER    :", per)
print("PBV    :", pbv)
print("ROE    :", roe)
print("D/E    :", debt_to_equity)
print("Div Yld:", dividend_yield)

print()

print("Score  :", score, "/100")
if score >= 80:
    status = "STRONG BUY"
elif score >= 60:
    status = "BUY"
elif score >= 40:
    status = "HOLD"
else:
    status = "SELL"

print("Status :", status)

print("=" * 50)