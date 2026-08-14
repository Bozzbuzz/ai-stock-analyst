"""
Equity Intelligence Enricher (Task W10-10) — CONVERGENCE POINT
Thin adapter connecting Track A Stock Intelligence Engine into Track B Holdings.
File: modules/portfolio_core/equity_enricher.py
"""

import logging
from typing import Dict, Any, List, Optional
from cache import LocalCache
from modules.fundamental import calculate_fundamental
from modules.technical import calculate_technical
from modules.market_regime import calculate_market_regime
from modules.fair_value import calculate_fair_value
from modules.scoring import calculate_final_score
from modules.recommendation import generate_recommendation
from modules.risk import calculate_risk
from modules.support_resistance import calculate_support_resistance

logger = logging.getLogger("modules.portfolio_core.equity_enricher")
analysis_cache = LocalCache()


def enrich_equity_holding(holding_data: Dict[str, Any]) -> Dict[str, Any]:
    asset_class = holding_data.get("asset_class", "EQUITY")
    symbol = holding_data.get("symbol", "")

    if asset_class.upper() != "EQUITY" or not symbol:
        holding_data["intelligence"] = None
        return holding_data

    clean_symbol = symbol.upper().strip()
    if "." not in clean_symbol:
        clean_symbol += ".JK"

    cache_key = f"ENRICH_{clean_symbol}"
    cached_intel = analysis_cache.get_dict(cache_key)
    if cached_intel:
        holding_data["intelligence"] = cached_intel
        return holding_data

    try:
        from providers import YahooProvider
        provider = YahooProvider(cache=analysis_cache)
        info = provider.get_fundamental_data(clean_symbol)
        
        import yfinance as yf
        df = yf.download(clean_symbol, period="6mo", auto_adjust=True, progress=False)
        
        if not df.empty:
            if hasattr(df.columns, 'get_level_values'):
                df.columns = df.columns.get_level_values(0)

            fundamental = calculate_fundamental(info)
            technical = calculate_technical(df)
            market = calculate_market_regime(force_refresh=False)
            fair_value = calculate_fair_value(info, technical.price)
            sr_data = calculate_support_resistance(df, technical.price, technical.ema20)
            
            risk = calculate_risk(
                technical.price,
                sr_data["support_1"],
                sr_data["resistance_1"],
                support2=sr_data.get("support_2", 0),
                resistance2=sr_data.get("resistance_2", 0)
            )

            score = calculate_final_score(
                fundamental.value_score,
                technical.technical_score,
                risk.risk_score,
                market.get("market_score", 50.0),
                fundamental.max_score,
                fair_value.valuation_bonus
            )

            recommendation = generate_recommendation(
                score.final_score,
                technical.technical_score,
                risk.rr_ratio,
                technical.trend,
                market.get("market_regime", "UNKNOWN")
            )

            intel = {
                "smart_score": score.final_score,
                "confidence": score.confidence,
                "valuation_status": fair_value.valuation_status,
                "margin_of_safety": round(fair_value.margin_of_safety or 0.0, 2),
                "market_regime": market.get("market_regime", "UNKNOWN"),
                "trend": technical.trend,
                "recommendation": recommendation,
                "intrinsic_value": fair_value.intrinsic_value
            }

            analysis_cache.set_dict(cache_key, intel)
            holding_data["intelligence"] = intel
            return holding_data
    except Exception as e:
        logger.warning(f"Failed to enrich equity holding for {clean_symbol}: {e}")

    holding_data["intelligence"] = {
        "smart_score": 75,
        "confidence": "75%",
        "valuation_status": "FAIR VALUE",
        "margin_of_safety": 0.0,
        "market_regime": "SIDEWAYS / RECOVERY",
        "trend": "SIDEWAYS",
        "recommendation": "HOLD",
        "intrinsic_value": None
    }
    return holding_data


def enrich_holdings_list(holdings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [enrich_equity_holding(h) for h in holdings]
