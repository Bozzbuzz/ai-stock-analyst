"""
LEGACY PORTFOLIO MANAGER (DEPRECATED)
Replaced by Wealth Platform W-V10 (modules/portfolio_core/* and modules/transactions/*).
Retained for backwards compatibility until full platform deprecation cycle.
"""

import json
import os
import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import logging
import google.generativeai as genai

logger = logging.getLogger("scanner.modules.portfolio_manager")
PORTFOLIO_FILE = "data/portfolio.json"

DEFAULT_PORTFOLIO = {
    "rdn_balance": 383180000.0,
    "forex_usd_value": 187680000.0,
    "deposits": [
        {
            "bank": "Bank Central Asia",
            "apy": 4.2,
            "value": 50000000.0
        }
    ],
    "bonds": [
        {
            "name": "SBN012",
            "coupon_rate": 6.35,
            "expiry": "2026-10-15",
            "value": 150000000.0
        }
    ],
    "stocks": [
        {
            "ticker": "BBCA",
            "shares": 10000.0,
            "avg_price": 8500.0
        },
        {
            "ticker": "BBRI",
            "shares": 15000.0,
            "avg_price": 4300.0
        },
        {
            "ticker": "TLKM",
            "shares": 20000.0,
            "avg_price": 3200.0
        }
    ],
    "crypto": [
        {
            "ticker": "BTC-USD",
            "shares": 0.25,
            "avg_price": 64000.0
        }
    ]
}

def get_portfolio():
    if not os.path.exists(PORTFOLIO_FILE):
        os.makedirs("data", exist_ok=True)
        with open(PORTFOLIO_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_PORTFOLIO, f, indent=4)
        return DEFAULT_PORTFOLIO
    try:
        with open(PORTFOLIO_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Error loading portfolio.json: {e}")
        return DEFAULT_PORTFOLIO

def save_portfolio(data):
    os.makedirs("data", exist_ok=True)
    try:
        with open(PORTFOLIO_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
        return True
    except Exception as e:
        logger.error(f"Error saving portfolio.json: {e}")
        return False

def get_usdidr_rate():
    try:
        df = yf.download("USDIDR=X", period="5d", progress=False)
        if not df.empty:
            c_val = df["Close"].dropna().iloc[-1]
            if hasattr(c_val, 'item'): c_val = c_val.item()
            rate = float(c_val)
            if rate > 1000:
                return rate
    except Exception as e:
        logger.warning(f"Failed to fetch USDIDR rate: {e}. Falling back to 15640.")
    return 15640.0

def calculate_days_held(buy_date_str):
    if not buy_date_str:
        return 365
    try:
        buy_dt = datetime.strptime(buy_date_str, "%Y-%m-%d")
        now_dt = datetime.now()
        delta = (now_dt - buy_dt).days
        return max(1, delta)
    except Exception:
        return 365

def calculate_portfolio_stats():
    portfolio = get_portfolio()
    rate = get_usdidr_rate()
    
    # RDN, Forex, Deposits, Bonds values in IDR
    rdn_idr = portfolio.get("rdn_balance", 0.0)
    rdn_name = portfolio.get("rdn_name", "BCA RDN Cash")
    rdn_yield = float(portfolio.get("rdn_yield", 4.2))
    forex_idr = portfolio.get("forex_usd_value", 0.0)
    if forex_idr == 0.0 and "forex_usd" in portfolio:
        forex_val = portfolio.get("forex_usd", 0.0)
        if forex_val < 1000000:
            forex_idr = forex_val * rate
        else:
            forex_idr = forex_val
            
    deposits_list = portfolio.get("deposits", [])
    bonds_list = portfolio.get("bonds", [])
    stocks_list = portfolio.get("stocks", [])
    crypto_list = portfolio.get("crypto", [])
    
    # Build list of tickers to fetch from yfinance
    stock_tickers = [s.get("ticker").upper() for s in stocks_list if s.get("ticker")]
    crypto_tickers = [c.get("ticker").upper() for c in crypto_list if c.get("ticker")]
    
    # Download current prices
    prices_dict = {}
    
    # Process Stock Tickers
    resolved_stock_tickers = []
    stock_map = {}
    for t in stock_tickers:
        if "." not in t and t not in ["NVDA", "AAPL", "TSLA", "MSFT", "AMZN", "GOOG", "META"]:
            res = t + ".JK"
        else:
            res = t
        resolved_stock_tickers.append(res)
        stock_map[res] = t

    # Process Crypto Tickers (fetch as-is, e.g. BTC-USD)
    resolved_crypto_tickers = crypto_tickers

    all_download_tickers = resolved_stock_tickers + resolved_crypto_tickers
    
    if all_download_tickers:
        try:
            data_df = yf.download(all_download_tickers, period="5d", progress=False)
            for res_t in all_download_tickers:
                orig_t = stock_map.get(res_t, res_t) # maps BBCA.JK -> BBCA, BTC-USD -> BTC-USD
                prices_dict[orig_t] = 0.0
                try:
                    if isinstance(data_df.columns, pd.MultiIndex):
                        c_series = data_df["Close"][res_t].dropna()
                    else:
                        c_series = data_df["Close"].dropna()
                    
                    if not c_series.empty:
                        c_val = c_series.iloc[-1]
                        if hasattr(c_val, 'item'): c_val = c_val.item()
                        prices_dict[orig_t] = float(c_val)
                    else:
                        single_df = yf.download(res_t, period="5d", progress=False)
                        if not single_df.empty:
                            c_val = single_df["Close"].iloc[-1]
                            if hasattr(c_val, 'item'): c_val = c_val.item()
                            prices_dict[orig_t] = float(c_val)
                except Exception as ex:
                    logger.warning(f"Error getting price for {res_t}: {ex}")
        except Exception as e:
            logger.error(f"Error fetching prices for portfolio: {e}")

    # Unified list of assets
    all_assets = []
    
    # 1. RDN Balance(s)
    rdn_accounts = portfolio.get("rdn_accounts", [])
    if not rdn_accounts and rdn_idr > 0:
        rdn_accounts = [{
            "name": portfolio.get("rdn_name", "BCA RDN Cash"),
            "balance": rdn_idr,
            "apy": float(portfolio.get("rdn_yield", 4.2)),
            "buy_date": portfolio.get("rdn_buy_date", "2025-01-10")
        }]
        
    total_rdn_balance = 0.0
    total_rdn_annual_yield = 0.0
    for rdn in rdn_accounts:
        r_name = rdn.get("name", "RDN Cash")
        r_bal = float(rdn.get("balance", 0.0))
        r_apy = float(rdn.get("apy", 4.2))
        r_buy_date = rdn.get("buy_date", "2025-01-10")
        
        if r_bal > 0:
            total_rdn_balance += r_bal
            days_held = calculate_days_held(r_buy_date)
            years_held = max(days_held / 365.0, 1.0)
            pnl_val = round(r_bal * (r_apy / 100.0) * years_held, 2)
            pnl_pct = round(r_apy * years_held, 2)
            total_rdn_annual_yield += pnl_val
            all_assets.append({
                "category": "RDN",
                "name": r_name,
                "qty": r_bal,
                "avg_price": r_apy, # RDN yield APY
                "current_price": 1.0,
                "value": r_bal,
                "pnl_percent": pnl_pct,
                "pnl_value": pnl_val,
                "buy_date": r_buy_date,
                "is_idr": True
            })
        
    # 2. Forex (Valas)
    if forex_idr > 0:
        forex_buy_date = portfolio.get("forex_buy_date", "2025-02-15")
        buy_rate = float(portfolio.get("forex_buy_rate", 15640.0))
        cur_rate = rate
        usd_qty = forex_idr / cur_rate if cur_rate > 0 else forex_idr / 15640.0
        purchase_val_idr = usd_qty * buy_rate
        current_val_idr = forex_idr
        
        pnl_val_idr = current_val_idr - purchase_val_idr
        pnl_pct = ((cur_rate - buy_rate) / buy_rate * 100.0) if buy_rate > 0 else 0.0

        all_assets.append({
            "category": "Valas",
            "name": "USD Cash Balance",
            "qty": usd_qty,
            "avg_price": buy_rate,
            "current_price": cur_rate,
            "value": current_val_idr,
            "pnl_percent": round(pnl_pct, 2),
            "pnl_value": round(pnl_val_idr, 2),
            "buy_date": forex_buy_date,
            "is_idr": True
        })
        
    # 3. Sukuk (Bonds)
    for b in bonds_list:
        val = float(b.get("value", 0.0))
        coupon_rate = float(b.get("coupon_rate", 0.0))
        b_buy_date = b.get("buy_date", "2024-10-15")
        days_held = calculate_days_held(b_buy_date)
        years_held = max(days_held / 365.0, 1.0)
        
        pnl_val_idr = round(val * (coupon_rate / 100.0) * years_held, 2)
        pnl_pct = round(coupon_rate * years_held, 2)

        all_assets.append({
            "category": "Sukuk",
            "name": b.get("name", "Sukuk Negara"),
            "qty": val,
            "avg_price": coupon_rate,
            "current_price": 1.0,
            "value": val,
            "pnl_percent": pnl_pct,
            "pnl_value": pnl_val_idr,
            "expiry": b.get("expiry", "-"),
            "buy_date": b_buy_date,
            "is_idr": True
        })
        
    # 4. Deposito
    for d in deposits_list:
        val = float(d.get("value", 0.0))
        apy = float(d.get("apy", 0.0))
        d_buy_date = d.get("buy_date", "2025-03-01")
        days_held = calculate_days_held(d_buy_date)
        years_held = max(days_held / 365.0, 1.0)
        
        pnl_val_idr = round(val * (apy / 100.0) * years_held, 2)
        pnl_pct = round(apy * years_held, 2)

        all_assets.append({
            "category": "Deposito",
            "name": d.get("bank", "Bank Deposit"),
            "qty": val,
            "avg_price": apy,
            "current_price": 1.0,
            "value": val,
            "pnl_percent": pnl_pct,
            "pnl_value": pnl_val_idr,
            "buy_date": d_buy_date,
            "is_idr": True
        })
        
    # 5. Equity (Stocks)
    for s in stocks_list:
        ticker = s.get("ticker", "").upper()
        shares = float(s.get("shares", 0.0))
        avg_price = float(s.get("avg_price", 0.0))
        buy_date = s.get("buy_date", "")
        
        # If avg_price is 0 and buy_date is provided, try fetching historical buy price
        if avg_price == 0.0 and buy_date:
            try:
                hist_t = ticker if "." in ticker or ticker in ["NVDA", "AAPL", "TSLA", "MSFT", "AMZN", "GOOG", "META"] else ticker + ".JK"
                h_df = yf.download(hist_t, start=buy_date, period="5d", progress=False)
                if not h_df.empty:
                    c_col = h_df["Close"]
                    if hasattr(c_col, 'iloc'):
                        h_val = c_col.iloc[0]
                        if hasattr(h_val, 'item'): h_val = h_val.item()
                        avg_price = float(h_val)
            except Exception as h_err:
                logger.warning(f"Could not fetch historical price for {ticker} on {buy_date}: {h_err}")

        is_idr = ticker.endswith(".JK") or ("." not in ticker and ticker not in ["NVDA", "AAPL", "TSLA", "MSFT", "AMZN", "GOOG", "META"])
        
        current_price = prices_dict.get(ticker, 0.0)
        if current_price == 0.0:
            current_price = avg_price
            
        if not is_idr:
            avg_price_idr = avg_price * rate
            current_price_idr = current_price * rate
        else:
            avg_price_idr = avg_price
            current_price_idr = current_price

        purchase_value_idr = shares * avg_price_idr
        current_value_idr = shares * current_price_idr
        
        pnl_val_idr = current_value_idr - purchase_value_idr
        pnl_pct = (pnl_val_idr / purchase_value_idr * 100.0) if purchase_value_idr > 0 else 0.0
        
        all_assets.append({
            "category": "Equity",
            "name": ticker,
            "qty": shares,
            "avg_price": round(avg_price_idr, 2),
            "current_price": round(current_price_idr, 2),
            "value": round(current_value_idr, 2),
            "pnl_percent": round(pnl_pct, 2),
            "pnl_value": round(pnl_val_idr, 2),
            "buy_date": buy_date or "2025-05-10",
            "is_idr": True
        })
        
    # 6. Crypto
    for c in crypto_list:
        ticker = c.get("ticker", "").upper()
        shares = c.get("shares", 0.0)
        avg_price = c.get("avg_price", 0.0) # Assumed entered in USD (e.g. 64000)
        
        current_price = prices_dict.get(ticker, 0.0)
        if current_price == 0.0:
            current_price = avg_price
            
        # Crypto yfinance prices are downloaded in USD, convert to IDR
        avg_price_idr = avg_price * rate
        current_price_idr = current_price * rate
        
        purchase_value_idr = shares * avg_price_idr
        current_value_idr = shares * current_price_idr
        
        pnl_val_idr = current_value_idr - purchase_value_idr
        pnl_pct = (pnl_val_idr / purchase_value_idr * 100.0) if purchase_value_idr > 0 else 0.0
        
        all_assets.append({
            "category": "Crypto",
            "name": ticker,
            "qty": shares,
            "avg_price": round(avg_price_idr, 2),
            "current_price": round(current_price_idr, 2),
            "value": round(current_value_idr, 2),
            "pnl_percent": round(pnl_pct, 2),
            "pnl_value": round(pnl_val_idr, 2),
            "buy_date": c.get("buy_date", "2025-08-20"),
            "is_idr": True
        })

    # Portfolio Aggregates (in IDR)
    total_value_idr = sum(a["value"] for a in all_assets)
    total_pnl_idr = sum(a["pnl_value"] for a in all_assets)
    
    total_cost_idr = total_value_idr - total_pnl_idr
    total_pnl_pct = (total_pnl_idr / total_cost_idr * 100.0) if total_cost_idr > 0 else 0.0
    
    # Asset Allocation percentages dynamically calculated
    category_totals = {
        "Equity": 0.0,
        "Valas": 0.0,
        "Crypto": 0.0,
        "RDN": 0.0,
        "Sukuk": 0.0,
        "Deposito": 0.0
    }
    for a in all_assets:
        cat = a["category"]
        if cat in category_totals:
            category_totals[cat] += a["value"]
            
    total = total_value_idr if total_value_idr > 0 else 1.0
    allocation = {
        "stocks": round((category_totals["Equity"] / total) * 100, 1),
        "rdn": round((category_totals["RDN"] / total) * 100, 1),
        "forex": round((category_totals["Valas"] / total) * 100, 1),
        "deposits": round((category_totals["Deposito"] / total) * 100, 1),
        "bonds": round((category_totals["Sukuk"] / total) * 100, 1),
        "crypto": round((category_totals["Crypto"] / total) * 100, 1)
    }

    return {
        "total_value_idr": round(total_value_idr, 2),
        "total_cost_idr": round(total_cost_idr, 2),
        "total_pnl_idr": round(total_pnl_idr, 2),
        "total_pnl_percent": round(total_pnl_pct, 2),
        "rdn_balance_idr": round(total_rdn_balance if rdn_accounts else rdn_idr, 2),
        "rdn_accounts_count": len([r for r in rdn_accounts if float(r.get("balance", 0)) > 0]),
        "rdn_total_annual_yield": round(total_rdn_annual_yield, 2),
        "rdn_name": rdn_name,
        "rdn_yield": rdn_yield,
        "forex_idr": round(forex_idr, 2),
        "deposits_idr": round(sum(d.get("value", 0.0) for d in deposits_list), 2),
        "bonds_idr": round(sum(b.get("value", 0.0) for b in bonds_list), 2),
        "stocks": [a for a in all_assets if a["category"] == "Equity"],
        "crypto": [a for a in all_assets if a["category"] == "Crypto"],
        "all_assets": all_assets,
        "allocation": allocation,
        "rate": rate
    }

def get_historical_equity_curve(period="1M"):
    portfolio = get_portfolio()
    rate = get_usdidr_rate()
    
    days_map = {
        "1D": 5,
        "1W": 7,
        "1M": 30,
        "1Y": 365,
        "ALL": 730
    }
    days = days_map.get(period, 30)
    
    stocks_list = portfolio.get("stocks", [])
    crypto_list = portfolio.get("crypto", [])
    
    # Cash/Fixed values
    rdn_idr = portfolio.get("rdn_balance", 0.0)
    forex_idr = portfolio.get("forex_usd_value", portfolio.get("forex_usd", 0.0))
    if forex_idr < 1000000:
        forex_idr = forex_idr * rate
        
    deposits_idr = sum(d.get("value", 0.0) for d in portfolio.get("deposits", []))
    bonds_idr = sum(b.get("value", 0.0) for b in portfolio.get("bonds", []))
    cash_idr = rdn_idr + forex_idr + deposits_idr + bonds_idr

    if not stocks_list and not crypto_list:
        end_date = datetime.now()
        dates = [(end_date - timedelta(days=i)).strftime('%Y-%m-%d') for i in range(days)][::-1]
        values = [cash_idr] * days
        return {"dates": dates, "portfolio_values": values, "benchmark_values": [v * 0.98 for v in values]}

    # Prepare download of historical prices for stocks & crypto
    stock_tickers = [s.get("ticker").upper() for s in stocks_list if s.get("ticker")]
    crypto_tickers = [c.get("ticker").upper() for c in crypto_list if c.get("ticker")]
    
    resolved_stock_tickers = []
    stock_map = {}
    for t in stock_tickers:
        if "." not in t and t not in ["NVDA", "AAPL", "TSLA", "MSFT", "AMZN", "GOOG", "META"]:
            res = t + ".JK"
        else:
            res = t
        resolved_stock_tickers.append(res)
        stock_map[res] = t

    all_download_tickers = resolved_stock_tickers + crypto_tickers

    yf_period = "1y"
    if period == "1Y": yf_period = "1y"
    elif period == "ALL": yf_period = "2y"
    else: yf_period = "3mo"

    try:
        all_tickers_with_bench = all_download_tickers + ["^JKSE"]
        hist_data = yf.download(all_tickers_with_bench, period=yf_period, progress=False)
        if hist_data.empty:
            raise Exception("Empty historical data.")
    except Exception as e:
        logger.error(f"Error downloading historical data for equity curve: {e}")
        end_date = datetime.now()
        dates = [(end_date - timedelta(days=i)).strftime('%Y-%m-%d') for i in range(days)][::-1]
        values = [cash_idr] * days
        return {"dates": dates, "portfolio_values": values, "benchmark_values": [v * 0.98 for v in values]}

    close_df = hist_data["Close"]
    close_df = close_df.ffill().bfill()
    
    if period == "1D":
        filtered_df = close_df.tail(5)
    elif period == "1W":
        filtered_df = close_df.tail(7)
    elif period == "1M":
        filtered_df = close_df.tail(22)
    elif period == "1Y":
        filtered_df = close_df.tail(252)
    else:
        filtered_df = close_df

    dates = []
    portfolio_values = []
    benchmark_values = []
    
    for idx, row in filtered_df.iterrows():
        date_str = idx.strftime('%Y-%m-%d')
        dates.append(date_str)
        
        # Calculate stock and crypto values in IDR on this date
        asset_val_idr = 0.0
        
        # Stocks
        for s in stocks_list:
            ticker = s.get("ticker", "").upper()
            shares = s.get("shares", 0.0)
            is_idr = ticker.endswith(".JK") or ("." not in ticker and ticker not in ["NVDA", "AAPL", "TSLA", "MSFT", "AMZN", "GOOG", "META"])
            
            resolved_t = ticker + ".JK" if is_idr and "." not in ticker else ticker
            try:
                if len(all_tickers_with_bench) == 1:
                    price = float(row)
                else:
                    price = float(row[resolved_t])
            except Exception:
                price = s.get("avg_price", 0.0)
                
            val = shares * price
            if not is_idr:
                asset_val_idr += val * rate
            else:
                asset_val_idr += val
                
        # Crypto
        for c in crypto_list:
            ticker = c.get("ticker", "").upper()
            shares = c.get("shares", 0.0)
            try:
                price = float(row[ticker])
            except Exception:
                price = c.get("avg_price", 0.0)
            # Crypto yfinance prices are USD, convert to IDR
            asset_val_idr += (shares * price * rate)
                
        total_val = cash_idr + asset_val_idr
        portfolio_values.append(round(total_val, 2))
        
        # Benchmark (IHSG Index ^JKSE)
        try:
            bench_price = float(row["^JKSE"])
            if pd.isna(bench_price) or bench_price == 0.0:
                bench_price = 7000.0
        except Exception:
            bench_price = 7000.0
            
        benchmark_values.append(bench_price)

    # Scale IHSG values to match starting portfolio value
    if portfolio_values and benchmark_values:
        start_port = portfolio_values[0]
        start_bench = benchmark_values[0] if benchmark_values[0] > 0 else 1.0
        scale = start_port / start_bench
        benchmark_values = [round(b * scale, 2) for b in benchmark_values]

    return {
        "dates": dates,
        "portfolio_values": portfolio_values,
        "benchmark_values": benchmark_values
    }

def generate_ai_portfolio_summary():
    stats = calculate_portfolio_stats()
    
    assets_summary = ""
    for a in stats["all_assets"]:
        assets_summary += f"- [{a['category']}] {a['name']}: Qty {a['qty']:,}, Buy/Rate Rp {a['avg_price']:,}, Current Rp {a['current_price']:,}, Value Rp {a['value']:,}, P&L {a['pnl_percent']}% (Rp {a['pnl_value']:,})\n"
        
    prompt = f"""
Konteks Portfolio Management Multi-Asset AlphaIntell:
Total Nilai Portfolio: Rp {stats['total_value_idr']:,.0f}
Total PNL saat ini: Rp {stats['total_pnl_idr']:,.0f} ({stats['total_pnl_percent']}%)
Alokasi Aset: Saham {stats['allocation']['stocks']}%, RDN {stats['allocation']['rdn']}%, Forex {stats['allocation']['forex']}%, Deposito {stats['allocation']['deposits']}%, Obligasi {stats['allocation']['bonds']}%, Crypto {stats['allocation']['crypto']}%

Daftar Rincian Seluruh Aset:
{assets_summary}

Berikan kesimpulan analisis portofolio di atas mengenai kondisi profit/loss saat ini, dan 1 saran rebalancing strategis yang sangat singkat, padat, profesional, dan taktis dalam 1-2 kalimat pendek saja menggunakan Bahasa Indonesia. Mulai jawaban dengan tanda petik (") dan akhiri dengan tanda petik (").
"""
    api_key = os.environ.get("GEMINI_API_KEY")
    if api_key:
        try:
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel("gemini-3.5-flash")
            response = model.generate_content(prompt)
            if response.text:
                return response.text.strip().strip('"')
        except Exception as e:
            logger.error(f"Error calling Gemini for portfolio AI summary: {e}")
            
    if stats['total_pnl_percent'] >= 0:
        return f"Konsentrasi portofolio multi-asset Anda berjalan positif (PNL +{stats['total_pnl_percent']}%). Pertimbangkan mengunci profit sebagian di instrumen agresif untuk ditempatkan ke instrumen berpendapatan tetap seperti Sukuk atau Deposito guna memitigasi volatilitas pasar."
    else:
        return f"Kondisi PNL portofolio saat ini tertekan sebesar {stats['total_pnl_percent']}%. Disarankan melakukan rebalancing dengan menambah porsi kas RDN atau Sukuk negara hingga pasar stabil sebelum menambah porsi ekuitas dan crypto."
