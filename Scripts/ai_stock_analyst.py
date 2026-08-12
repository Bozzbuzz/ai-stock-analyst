import sys
import os
# Add project root directory to path for loading config, cache, etc.
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import yfinance as yf
import pandas as pd
import logging
from logging_config import setup_logging

setup_logging()
logger = logging.getLogger("scanner.analyst")

from modules.fundamental import calculate_fundamental
from modules.technical import calculate_technical
from modules.risk import calculate_risk
from modules.scoring import calculate_final_score
from modules.recommendation import generate_recommendation
from modules.market_regime import calculate_market_regime
from modules.fair_value import calculate_fair_value
from modules.support_resistance import calculate_support_resistance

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
# DOWNLOAD DATA
# =====================================

from providers import YahooProvider
from cache import LocalCache
cache = LocalCache()
provider = YahooProvider(cache=cache)
info = provider.get_fundamental_data(ticker)

df = yf.download(
    ticker,
    period="1y",
    auto_adjust=True,
    progress=False
)

if df.empty:

    print("Data tidak ditemukan.")
    sys.exit()

if isinstance(df.columns, pd.MultiIndex):

    df.columns = df.columns.get_level_values(0)

# =====================================
# MODULES
# =====================================

fundamental = calculate_fundamental(info)

technical = calculate_technical(df)

market = calculate_market_regime()

fair_value = calculate_fair_value(
    info,
    technical.price
)
# =====================================
# SUPPORT RESISTANCE (ADAPTIVE STRUCTURAL)
# =====================================
sr_data = calculate_support_resistance(df, technical.price, technical.ema20)
support_1 = sr_data["support_1"]
support_2 = sr_data["support_2"]
resistance_1 = sr_data["resistance_1"]
resistance_2 = sr_data["resistance_2"]

# =====================================
# RISK MODULE
# =====================================

risk = calculate_risk(
    technical.price,
    support_1,
    resistance_1,
    support_2,
    resistance_2
)

# =====================================
# FINAL SCORE
# =====================================

score = calculate_final_score(
    value_score=fundamental.value_score,
    technical_score=technical.technical_score,
    risk_score=risk.risk_score,
    market_score=market["market_score"],
    max_score_used=fundamental.max_score,
    valuation_bonus=fair_value.valuation_bonus
)
final_score_with_bonus = score.final_score

# =====================================
# RECOMMENDATION
# =====================================

recommendation = generate_recommendation(
    final_score_with_bonus,
    technical.technical_score,
    risk.rr_ratio,
    technical.trend,
    market["market_regime"],
    market_score=market.get("market_score")
)

# =====================================
# OUTPUT
# =====================================

print("=" * 80)
print("AI STOCK ANALYST V8")
print("=" * 80)

print()
print("SAHAM :", ticker_input)

print()
print("MARKET REGIME")
print("-" * 80)

print("IHSG PRICE      :", market["ihsg_price"])
print("IHSG EMA50      :", market["ihsg_ema50"])
print("IHSG EMA200     :", market["ihsg_ema200"])
print("IHSG RSI        :", market["ihsg_rsi"])

print()

print("MARKET SCORE    :", market["market_score"])
print("MARKET STRENGTH :", market["market_strength"])
print("MARKET REGIME   :", market["market_regime"])

print()

print("VALUE SCORE")
print("-" * 80)

print("PER             :", fundamental.per)
print("PBV             :", fundamental.pbv)
print("ROE             :", fundamental.roe)

print()

print("VALUE SCORE     :", fundamental.value_score)

print()


print("FAIR VALUE ANALYSIS")
print("-" * 80)

print("EPS             :", fair_value.eps)
print("BOOK VALUE      :", fair_value.book_value)

print()

print("GRAHAM VALUE    :", fair_value.graham_value)
print("PE FAIR VALUE   :", fair_value.pe_fair_value)

print()

print("INTRINSIC VALUE :", fair_value.intrinsic_value)

print(
    "MOS             :",
    fair_value.margin_of_safety,
    "%"
)

print(
    "STATUS          :",
    fair_value.valuation_status
)

print()

print("TECHNICAL")
print("-" * 80)

print("PRICE           :", technical.price)

print("EMA20           :", technical.ema20)
print("EMA50           :", technical.ema50)
print("EMA200          :", technical.ema200)

print()

print("RSI             :", technical.rsi)

print("MACD            :", technical.macd)
print("MACD SIGNAL     :", technical.macd_signal)
print("MACD HIST       :", technical.macd_hist)

print()

print("VOLUME          :", technical.volume)
print("VOLUME MA20     :", technical.volume_ma20)

print()

print("TECH SCORE      :", technical.technical_score)

print("TREND           :", technical.trend)

print()

print("TRADING PLAN")
print("-" * 80)

print("SUPPORT 1       :", support_1)
print("SUPPORT 2       :", support_2)

print("RESISTANCE 1    :", resistance_1)
print("RESISTANCE 2    :", resistance_2)

print()

print("BUY ZONE        :", risk.buy_low, "-", risk.buy_high)

print("STOP LOSS       :", risk.stop_loss)

print("TP1             :", risk.tp1)
print("TP2             :", resistance_2)

print()

print("RISK            :", risk.risk)
print("REWARD          :", risk.reward)

print("RR RATIO        : 1 :", risk.rr_ratio)

print()

print("FINAL RESULT")
print("-" * 80)

print("VALUE SCORE     :", fundamental.value_score)
print("TECH SCORE      :", technical.technical_score)
print("RISK SCORE      :", risk.risk_score)
print("MARKET SCORE    :", market["market_score"])

print()

print("BASE SCORE      :", score.final_score)

print(
    "VALUATION BONUS :",
    fair_value.valuation_bonus
)

print()

print(
    "FINAL SCORE     :",
    final_score_with_bonus
)

print("CONFIDENCE      :", score.confidence)

print()

print("RECOMMENDATION  :", recommendation)

print()
print("=" * 80)