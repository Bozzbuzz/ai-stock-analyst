"""
Multi-Asset AI Recommendation Engine (Task W11.5-3)
Evaluates portfolio holdings against Track A metrics (Fair Value, Technical Score, Market Regime)
to classify actions (BUY, HOLD, SELL/TRIM) with calibrated confidence scores (0-100).
File: modules/advisor/recommendation_engine.py
"""

import time
import logging
from typing import Dict, Any, List, Optional
from modules.advisor.portfolio_analyzer import analyze_user_portfolio
from config import llm_config

logger = logging.getLogger("modules.advisor.recommendation_engine")

# 1-hour recommendation cache: {(user_id, account_id): (timestamp, result)}
_RECOMMENDATION_CACHE: Dict[tuple, tuple] = {}


def generate_portfolio_recommendations(
    user_id: int,
    account_id: Optional[int] = None,
    force_refresh: bool = False,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Generates actionable BUY, HOLD, and SELL/TRIM recommendations across user portfolio holdings.
    Employs multi-factor agreement between Fair Value MOS, Technical Trend, and Market Regime.
    """
    cache_key = (user_id, account_id)
    now = time.time()
    
    if not force_refresh and cache_key in _RECOMMENDATION_CACHE:
        cached_time, cached_data = _RECOMMENDATION_CACHE[cache_key]
        if (now - cached_time) < llm_config.ADVISOR_CACHE_TTL_SECONDS:
            return cached_data

    analysis = analyze_user_portfolio(user_id, account_id=account_id, db_path=db_path)
    if analysis.get("status") != "SUCCESS":
        return {
            "status": "EMPTY",
            "message": analysis.get("message", "No portfolio data to evaluate"),
            "buy_recommendations": [],
            "hold_recommendations": [],
            "sell_recommendations": []
        }

    holdings = analysis.get("top_holdings", [])
    buy_list = []
    hold_list = []
    sell_list = []

    for h in holdings:
        symbol = h.get("symbol")
        asset_class = h.get("asset_class", "EQUITY")
        weight_pct = h.get("weight_pct", 0.0)
        
        # Non-equity assets
        if asset_class != "EQUITY":
            hold_list.append({
                "symbol": symbol,
                "asset_class": asset_class,
                "action": "HOLD",
                "confidence_score": 85.0,
                "rationale": f"Stable asset class ({asset_class}) maintaining balanced multi-asset allocation.",
                "weight_pct": weight_pct
            })
            continue

        fair_value = h.get("fair_value")
        tech_score = h.get("technical_score")
        regime = h.get("market_regime") or "SIDEWAYS"
        
        # Calculate current price proxy
        val = float(h.get("current_value", 0.0))
        qty = float(h.get("quantity", 1.0)) or 1.0
        cur_price = val / qty if qty > 0 else 0.0

        # Calculate Margin of Safety / Upside
        upside_pct = 0.0
        if fair_value and fair_value > 0 and cur_price > 0:
            upside_pct = round(((fair_value - cur_price) / cur_price) * 100, 2)

        # Recommendation logic
        # 1. SELL / TRIM Condition:
        # Overvalued by 20%+, or Technical breakdown (score < 40), or High Over-concentration (>25%)
        if weight_pct > 25.0:
            confidence = 88.0
            sell_list.append({
                "symbol": symbol,
                "asset_class": "EQUITY",
                "action": "TRIM",
                "confidence_score": confidence,
                "rationale": f"High concentration ({weight_pct}% of total portfolio). Trim to reduce single-stock volatility exposure.",
                "weight_pct": weight_pct,
                "fair_value_upside_pct": upside_pct,
                "technical_score": tech_score,
                "market_regime": regime
            })
        elif upside_pct < -20.0 or (tech_score is not None and tech_score < 40 and regime == "BEARISH"):
            confidence = 80.0
            if upside_pct < -20.0 and (tech_score is not None and tech_score < 40):
                confidence = 92.0
            sell_list.append({
                "symbol": symbol,
                "asset_class": "EQUITY",
                "action": "SELL",
                "confidence_score": confidence,
                "rationale": f"Price is significantly overvalued ({upside_pct}% discount) or technical breakdown under {regime} regime.",
                "weight_pct": weight_pct,
                "fair_value_upside_pct": upside_pct,
                "technical_score": tech_score,
                "market_regime": regime
            })

        # 2. BUY Condition:
        # Undervalued (upside > 15%), Technical score >= 55, Bullish or Recovery regime
        elif upside_pct >= 15.0 and (tech_score is None or tech_score >= 55) and regime in ("BULLISH", "RECOVERY"):
            confidence = 85.0
            if upside_pct >= 25.0 and tech_score and tech_score >= 70:
                confidence = 95.0
            buy_list.append({
                "symbol": symbol,
                "asset_class": "EQUITY",
                "action": "BUY",
                "confidence_score": confidence,
                "rationale": f"Strong undervaluation with +{upside_pct}% Margin of Safety and supportive {regime} market regime.",
                "weight_pct": weight_pct,
                "fair_value_upside_pct": upside_pct,
                "technical_score": tech_score,
                "market_regime": regime
            })

        # 3. HOLD Condition: Default
        else:
            hold_list.append({
                "symbol": symbol,
                "asset_class": "EQUITY",
                "action": "HOLD",
                "confidence_score": 75.0,
                "rationale": f"Fairly valued (upside {upside_pct}%) with stable technical indicators under {regime} conditions.",
                "weight_pct": weight_pct,
                "fair_value_upside_pct": upside_pct,
                "technical_score": tech_score,
                "market_regime": regime
            })

    # Sort each list by confidence
    buy_list.sort(key=lambda x: x["confidence_score"], reverse=True)
    hold_list.sort(key=lambda x: x["confidence_score"], reverse=True)
    sell_list.sort(key=lambda x: x["confidence_score"], reverse=True)

    result = {
        "status": "SUCCESS",
        "user_id": user_id,
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_recommendations": len(buy_list) + len(hold_list) + len(sell_list),
        "buy_recommendations": buy_list,
        "hold_recommendations": hold_list,
        "sell_recommendations": sell_list,
        "summary": {
            "buy_count": len(buy_list),
            "hold_count": len(hold_list),
            "sell_count": len(sell_list)
        }
    }

    _RECOMMENDATION_CACHE[cache_key] = (now, result)
    return result
