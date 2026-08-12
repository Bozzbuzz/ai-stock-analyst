import sys
import os
# Add project root directory to path for loading config, cache, etc.
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import time
import logging
import concurrent.futures
from tabulate import tabulate
import json

import config
from logging_config import setup_logging
from providers import (
    YahooProvider, TechnicalResult, FundamentalResult, 
    RiskResult, FairValueResult, ScoreResult
)
from cache import LocalCache
from export_manager import ExportManager
from modules.scoring import calculate_final_score

# Import analytical modules
from modules.fundamental import calculate_fundamental
from modules.technical import calculate_technical
from modules.market_regime import calculate_market_regime
from modules.fair_value import calculate_fair_value
from modules.risk import calculate_risk
from modules.recommendation import generate_recommendation
from modules.support_resistance import calculate_support_resistance
from modules.relative_strength import calculate_relative_strength
from modules.ranking import calculate_smart_ranking_score

# Define fallback tqdm progress bar if tqdm is not installed
try:
    from tqdm import tqdm
except ImportError:
    class tqdm:
        def __init__(self, iterable, total=None, desc="", **kwargs):
            self.iterable = iterable
            self.total = total or len(iterable)
            self.desc = desc
            self.n = 0
            self.start_time = time.time()
            
        def __iter__(self):
            for item in self.iterable:
                yield item
                self.update(1)
                
        def update(self, n=1):
            self.n += n
            pct = int((self.n / self.total) * 100)
            elapsed = time.time() - self.start_time
            eta = (elapsed / self.n) * (self.total - self.n) if self.n > 0 else 0
            # Print to stderr to avoid interfering with stdout redirection if any
            sys.stderr.write(f"\r{self.desc}: [{pct}%] {self.n}/{self.total} elapsed: {elapsed:.1f}s, ETA: {eta:.1f}s")
            sys.stderr.flush()
            if self.n == self.total:
                sys.stderr.write("\n")
                sys.stderr.flush()

# Setup root and script logger
setup_logging()
logger = logging.getLogger("scanner.main")

def analyze_ticker(ticker_input: str, provider: YahooProvider, market_regime: dict, local_data: dict) -> dict:
    try:
        ticker = ticker_input.upper()
        if "." not in ticker:
            ticker += ".JK"
            
        logger.info(f"Starting analysis for {ticker}...")

        # 1. Fetch market dataframe from batch or fallback download
        if local_data and ticker in local_data:
            df = local_data[ticker]
            logger.info(f"Loaded batch data for {ticker}")
        else:
            logger.warning(f"Batch data missing for {ticker}. Fetching single ticker...")
            # Fallback download (single ticker download)
            df_dict = provider.download_batch_market_data([ticker_input])
            if ticker in df_dict:
                df = df_dict[ticker]
            elif ticker_input.upper() in df_dict:
                df = df_dict[ticker_input.upper()]
                ticker = ticker_input.upper()
            else:
                logger.error(f"Data not found for {ticker_input}")
                return {"Ticker": ticker_input, "Status": "Data Not Found"}

        if df.empty:
            logger.error(f"DataFrame empty for {ticker}")
            return {"Ticker": ticker_input, "Status": "Data Not Found"}

        # 2. Fetch fundamental stock information
        info = provider.get_fundamental_data(ticker)
        if not info:
            logger.warning(f"No fundamental info found for {ticker}")

        # 3. Concurrently calculate independent analytical modules (Technical and Fundamental)
        # Objectives 18: Run concurrently if no dependency exists
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as inner_exec:
            future_tech = inner_exec.submit(calculate_technical, df)
            future_fund = inner_exec.submit(calculate_fundamental, info)
            
            # Wait with config timeout protection
            technical = future_tech.result(timeout=config.DOWNLOAD_TIMEOUT)
            fundamental = future_fund.result(timeout=config.DOWNLOAD_TIMEOUT)

        # 4. Concurrently calculate Fair Value and Support/Resistance (both depend on technical.price)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as inner_exec2:
            future_fv = inner_exec2.submit(calculate_fair_value, info, technical.price)
            future_sr = inner_exec2.submit(calculate_support_resistance, df, technical.price, technical.ema20)
            
            fair_value = future_fv.result(timeout=config.DOWNLOAD_TIMEOUT)
            sr_dict = future_sr.result(timeout=config.DOWNLOAD_TIMEOUT)

        support_1 = sr_dict["support_1"]
        support_2 = sr_dict["support_2"]
        resistance_1 = sr_dict["resistance_1"]
        resistance_2 = sr_dict["resistance_2"]

        # 5. Calculate Risk Reward metrics
        risk = calculate_risk(technical.price, support_1, resistance_1, support_2, resistance_2)

        # 6. Scoring Engine calculation
        score = calculate_final_score(
            value_score=fundamental.value_score,
            technical_score=technical.technical_score,
            risk_score=risk.risk_score,
            market_score=market_regime.get("market_score", 50),
            growth_score=fundamental.growth_score,
            sentiment_score=50.0,
            max_score_used=fundamental.max_score,
            data_completeness=fundamental.data_completeness,
            valuation_bonus=fair_value.valuation_bonus
        )

        # 7. Relative Strength calculation (V8.5)
        rs_res = calculate_relative_strength(df)

        # 8. Smart Watchlist Ranking calculation (V9)
        smart_res = calculate_smart_ranking_score(
            existing_final_score=score.final_score,
            rs_score=rs_res.rs_score,
            fair_value_score=fair_value.fair_value_score,
            stock_df=df
        )

        # 9. Generate recommendation using score.final_score
        recommendation = generate_recommendation(
            score.final_score,
            technical.technical_score,
            risk.rr_ratio,
            technical.trend,
            market_regime.get("market_regime", "UNKNOWN"),
            daily_turnover_avg=smart_res.avg_daily_turnover,
            market_score=market_regime.get("market_score")
        )

        logger.info(f"Finished analysis for {ticker} successfully.")

        return {
            "Ticker": ticker,
            "Price": technical.price,
            "BaseScore": score.final_score,
            "RS Score": rs_res.rs_score,
            "RS Label": rs_res.rs_label,
            "FV Score": fair_value.fair_value_score,
            "SmartScore": smart_res.smart_score,
            "Trend": technical.trend,
            "MOS (%)": fair_value.margin_of_safety if fair_value.margin_of_safety is not None else 0,
            "Rec": recommendation,
            "Risk/Reward": f"1:{risk.rr_ratio}" if risk.rr_ratio > 0 else "N/A",
            "AvgTurnover": smart_res.avg_daily_turnover,
            "IsExcluded": smart_res.is_excluded_by_liquidity
        }

    except Exception as e:
        logger.error(f"Error analyzing ticker {ticker_input}: {str(e)}", exc_info=True)
        return {"Ticker": ticker_input, "Status": f"Error: {str(e)}"}

def load_watchlist():
    if len(sys.argv) > 1:
        logger.info("Loading watchlist from CLI arguments.")
        return [t.upper() for t in sys.argv[1:]]
        
    if os.path.exists(config.WATCHLIST_TXT_PATH):
        try:
            with open(config.WATCHLIST_TXT_PATH, "r", encoding="utf-8") as f:
                tickers = [line.strip().upper() for line in f if line.strip() and not line.strip().startswith("#")]
                if tickers:
                    logger.info(f"Loading watchlist from SSOT: {config.WATCHLIST_TXT_PATH}")
                    return tickers
        except Exception as e:
            logger.error(f"Error reading {config.WATCHLIST_TXT_PATH}: {str(e)}")

    if os.path.exists(config.WATCHLIST_JSON_PATH):
        try:
            with open(config.WATCHLIST_JSON_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    logger.info(f"Loading watchlist fallback from {config.WATCHLIST_JSON_PATH}")
                    return [t.upper() for t in data if isinstance(t, str)]
                elif isinstance(data, dict) and "tickers" in data:
                    logger.info(f"Loading watchlist fallback from {config.WATCHLIST_JSON_PATH}")
                    return [t.upper() for t in data["tickers"] if isinstance(t, str)]
        except Exception as e:
            logger.error(f"Error reading {config.WATCHLIST_JSON_PATH}: {str(e)}")

    logger.info("Using default watchlist.")
    return config.DEFAULT_WATCHLIST

def main():
    tickers = load_watchlist()
    logger.info(f"Starting scanner for {len(tickers)} stocks...")
    
    # Instantiate components
    cache = LocalCache()
    provider = YahooProvider(cache=cache)
    export_manager = ExportManager()
    
    start_time = time.time()
    
    # 1. Pre-cache market regime ONCE (Objective 4)
    logger.info("Caching IHSG Market Regime...")
    market_regime = calculate_market_regime(force_refresh=True)

    # 2. Convert standard tickers list for batch download (auto-add .JK if needed)
    download_tickers = []
    for t in tickers:
        t_upper = t.upper()
        if "." not in t_upper:
            download_tickers.append(t_upper + ".JK")
        else:
            download_tickers.append(t_upper)
            
    # Include original tickers as fallbacks
    download_tickers.extend([t.upper() for t in tickers if "." not in t])
    download_tickers = list(set(download_tickers))

    # 3. Batch download market data (Objective 1)
    local_data = provider.download_batch_market_data(download_tickers)

    results = []
    
    # 4. Dynamic workers sizing (Objective 3)
    dynamic_workers = min(
        max(1, (os.cpu_count() or 4) * 2),
        len(tickers),
        config.MAX_WORKERS
    )
    logger.info(f"Using ThreadPoolExecutor with {dynamic_workers} dynamic workers...")

    # 5. Process scanning with tqdm progress bar and timeout protection
    # We write logs to files and display tqdm in stdout
    with concurrent.futures.ThreadPoolExecutor(max_workers=dynamic_workers) as executor:
        # Submit all tickers
        future_to_ticker = {
            executor.submit(analyze_ticker, t, provider, market_regime, local_data): t 
            for t in tickers
        }
        
        # Wrap futures completion in tqdm progress bar
        futures_list = list(future_to_ticker.keys())
        pbar = tqdm(futures_list, total=len(futures_list), desc="Scanning watchlist")
        
        for future in pbar:
            ticker = future_to_ticker[future]
            try:
                # Add timeout protection (Objective 9)
                res = future.result(timeout=config.DOWNLOAD_TIMEOUT)
                results.append(res)
            except concurrent.futures.TimeoutError:
                logger.error(f"Analysis timed out for ticker: {ticker}")
                results.append({"Ticker": ticker, "Status": "Timeout Error"})
            except Exception as exc:
                logger.error(f"Ticker {ticker} generated an exception: {exc}")
                results.append({"Ticker": ticker, "Status": f"Exception: {exc}"})

    # Sort results by SmartScore descending
    valid_results = [r for r in results if "SmartScore" in r]
    error_results = [r for r in results if "SmartScore" not in r]

    # Hard Filter: Separate liquid vs illiquid (< Rp 500 Juta turnover)
    liquid_results = [r for r in valid_results if not r.get("IsExcluded", False)]
    excluded_liquidity_results = [r for r in valid_results if r.get("IsExcluded", False)]

    liquid_results.sort(key=lambda x: x["SmartScore"], reverse=True)
    excluded_liquidity_results.sort(key=lambda x: x["SmartScore"], reverse=True)
    
    # 6. Apply Rank to sorted liquid Top 10 results
    top_results = []
    for rank, item in enumerate(liquid_results[:10], 1):
        top_item = {
            "Rank": rank,
            "Ticker": item["Ticker"],
            "Price": item["Price"],
            "SmartScore": item["SmartScore"],
            "BaseScore": item["BaseScore"],
            "RS (Score/Label)": f"{item['RS Score']} ({item['RS Label']})",
            "FV Score": item["FV Score"],
            "Trend": item["Trend"],
            "MOS (%)": item["MOS (%)"],
            "Rec": item["Rec"],
            "Risk/Reward": item["Risk/Reward"]
        }
        top_results.append(top_item)

    excluded_table = []
    for item in excluded_liquidity_results:
        excluded_item = {
            "Ticker": item["Ticker"],
            "Price": item["Price"],
            "SmartScore": item["SmartScore"],
            "AvgTurnover (IDR)": f"Rp {item['AvgTurnover']:,.0f}",
            "Reason": "Hard Filter: Turnover < Rp 500 Juta/day"
        }
        excluded_table.append(excluded_item)

    elapsed = time.time() - start_time
    logger.info(f"Scan completed in {elapsed:.2f} seconds")
    
    # Output to stdout
    print("\n==================================================================================")
    print("V9 SMART WATCHLIST RANKING (TOP 10 BEST STOCKS TODAY)")
    print("==================================================================================")
    if top_results:
        print(tabulate(top_results, headers="keys", tablefmt="grid"))
    else:
        print("No valid liquid stocks found.")

    if excluded_table:
        print("\n----------------------------------------------------------------------------------")
        print("EXCLUDED LOW LIQUIDITY STOCKS (HARD FILTER AUDIT TABLE)")
        print("----------------------------------------------------------------------------------")
        print(tabulate(excluded_table, headers="keys", tablefmt="grid"))

    if error_results:
        print("\n--- ERROR RESULTS ---")
        print(tabulate(error_results, headers="keys", tablefmt="grid"))

    # 7. Automatically export results to CSV, Excel, JSON
    if top_results:
        logger.info("Exporting scan reports...")
        export_paths = export_manager.export_results(top_results)
        logger.info(f"Reports saved: {export_paths}")

if __name__ == "__main__":
    main()
