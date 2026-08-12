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
max_score = 0

# PER Score (max 20)
if per is not None:
    max_score += 20
    if per < 10:
        score += 20
    elif per < 15:
        score += 15
    elif per < 20:
        score += 10
    else:
        score += 5

# PBV Score (max 20)
if pbv is not None:
    max_score += 20
    if pbv < 1:
        score += 20
    elif pbv < 2:
        score += 15
    elif pbv < 3:
        score += 10
    else:
        score += 5

# ROE Score (max 20)
if roe is not None:
    max_score += 20
    roe_pct = roe * 100 if roe <= 1.0 else roe
    if roe_pct > 20:
        score += 20
    elif roe_pct > 15:
        score += 15
    elif roe_pct > 10:
        score += 10
    elif roe_pct > 5:
        score += 5

# Debt to Equity Score (max 20)
if debt_to_equity is not None:
    max_score += 20
    if debt_to_equity < 50:
        score += 20
    elif debt_to_equity < 100:
        score += 15
    elif debt_to_equity < 200:
        score += 10
    else:
        score += 5

# Dividend Yield Score (max 20)
if dividend_yield is not None:
    max_score += 20
    div_pct = dividend_yield * 100 if dividend_yield <= 1.0 else dividend_yield
    if div_pct > 8:
        score += 20
    elif div_pct > 5:
        score += 15
    elif div_pct > 3:
        score += 10
    else:
        score += 5

if max_score > 0:
    final_val_score = round((score / max_score) * 100)
else:
    final_val_score = 0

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

print("Score  :", final_val_score, "/100")
if final_val_score >= 80:
    status = "STRONG BUY"
elif final_val_score >= 60:
    status = "BUY"
elif final_val_score >= 40:
    status = "HOLD"
else:
    status = "SELL"

print("Status :", status)

print("=" * 50)