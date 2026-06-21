import yfinance as yf

ticker = "BBRI.JK"

df = yf.download(
    ticker,
    period="6mo",
    auto_adjust=True,
    progress=False
)

df.columns = df.columns.get_level_values(0)

current_price = df["Close"].iloc[-1]

support = df["Low"].tail(20).min()

resistance = df["High"].tail(20).max()

buy_area_low = round(support * 1.00, 0)
buy_area_high = round(support * 1.03, 0)

tp1 = round(resistance * 0.98, 0)
tp2 = round(resistance * 1.05, 0)

stop_loss = round(support * 0.97, 0)

print("=" * 50)
print("SWING TRADING ANALYSIS")
print("=" * 50)

print("Ticker       :", ticker)
print("Harga Saat Ini:", current_price)

print()

print("Support      :", support)
print("Resistance   :", resistance)

print()

print("BUY AREA     :", buy_area_low, "-", buy_area_high)
print("TP1          :", tp1)
print("TP2          :", tp2)
print("STOP LOSS    :", stop_loss)

print("=" * 50)