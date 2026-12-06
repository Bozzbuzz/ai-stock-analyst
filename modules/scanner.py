import yfinance as yf
import pandas as pd
import concurrent.futures
import logging

from modules.fundamental import calculate_fundamental
from modules.technical import calculate_technical
from modules.market_regime import calculate_market_regime
from modules.fair_value import calculate_fair_value
from modules.risk import calculate_risk
from modules.scoring import calculate_final_score
from modules.recommendation import generate_recommendation
from modules.support_resistance import calculate_support_resistance

logger = logging.getLogger("scanner.modules.scanner")

def analyze_ticker_lite(ticker_input):
    """
    Lightweight analyzer for dashboard. 
    Returns dictionary with summary info.
    """
    try:
        ticker = ticker_input.upper()
        if "." not in ticker:
            ticker += ".JK"
            
        stock = yf.Ticker(ticker)
        df = yf.download(
            ticker,
            period="1y",
            auto_adjust=True,
            progress=False
        )
        
        if df.empty and "." not in ticker_input:
            ticker = ticker_input.upper()
            stock = yf.Ticker(ticker)
            df = yf.download(
                ticker,
                period="1y",
                auto_adjust=True,
                progress=False
            )
            
        if df.empty:
            return None

        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        from providers import YahooProvider
        from cache import LocalCache
        cache = LocalCache()
        provider = YahooProvider(cache=cache)
        info = provider.get_fundamental_data(ticker)
        
        # Run modules
        fundamental = calculate_fundamental(info)
        technical = calculate_technical(df)
        market = calculate_market_regime()
        fair_value = calculate_fair_value(info, technical.price)
        
        sr_data = calculate_support_resistance(df, technical.price, technical.ema20)
        support_1 = sr_data["support_1"]
        resistance_1 = sr_data["resistance_1"]
        
        risk = calculate_risk(technical.price, support_1, resistance_1)
        
        score = calculate_final_score(
            value_score=fundamental.value_score,
            technical_score=technical.technical_score,
            risk_score=risk.risk_score,
            market_score=market.get("market_score", 50.0),
            growth_score=getattr(fundamental, "growth_score", 0.0),
            sentiment_score=50.0,
            max_score_used=fundamental.max_score,
            data_completeness=getattr(fundamental, "data_completeness", None),
            valuation_bonus=fair_value.valuation_bonus
        )
        
        final_score_with_bonus = score.final_score
        
        recommendation = generate_recommendation(
            final_score_with_bonus,
            technical.technical_score,
            risk.rr_ratio,
            technical.trend,
            market["market_regime"],
            data_completeness=getattr(fundamental, "data_completeness", None),
            eps=info.get("trailingEps")
        )
        
        return {
            "ticker": ticker,
            "company_name": info.get("shortName", ticker),
            "price": technical.price,
            "score": final_score_with_bonus,
            "trend": technical.trend,
            "mos": round(fair_value.margin_of_safety or 0.0, 2),
            "recommendation": recommendation,
            "risk_reward": f"1:{risk.rr_ratio}" if risk.rr_ratio > 0 else "N/A",
            "buy_low": risk.buy_low,
            "buy_high": risk.buy_high
        }

    except Exception as e:
        logger.error(f"Error analyzing ticker {ticker_input}: {str(e)}", exc_info=True)
        return None

def scan_watchlist(tickers):
    """
    Scans a list of tickers concurrently and returns sorted results.
    """
    calculate_market_regime(force_refresh=True)
    
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        future_to_ticker = {executor.submit(analyze_ticker_lite, t): t for t in tickers}
        for future in concurrent.futures.as_completed(future_to_ticker):
            res = future.result()
            if res:
                results.append(res)
                
    results.sort(key=lambda x: x["score"], reverse=True)
    return results
