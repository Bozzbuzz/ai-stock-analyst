import yfinance as yf

ticker = yf.Ticker("BBRI.JK")
info = ticker.info

print("=" * 50)
print("ANALISA SAHAM BBRI")
print("=" * 50)

print(f"Nama Perusahaan : {info.get('longName')}")
print(f"Harga Saat Ini  : {info.get('currentPrice')}")
print(f"Market Cap      : {info.get('marketCap'):,}")

print("\nVALUASI")
print("-" * 50)

print(f"PER             : {info.get('trailingPE')}")
print(f"PBV             : {info.get('priceToBook')}")
print(f"Dividend Yield  : {info.get('dividendYield')}")

print("\nHISTORICAL")
print("-" * 50)

print(f"52 Week High    : {info.get('fiftyTwoWeekHigh')}")
print(f"52 Week Low     : {info.get('fiftyTwoWeekLow')}")

print("=" * 50)