"""
Risk Factor Attribution Engine (Task W12-5)
Deconstructs total portfolio risk across 5 systematic & idiosyncratic risk factors
and flags concentration limit breaches.
File: modules/risk_management/risk_attribution.py
"""

import logging
from typing import Dict, Any, List, Optional
from modules.advisor.portfolio_analyzer import analyze_user_portfolio

logger = logging.getLogger("modules.risk_management.risk_attribution")


def calculate_risk_factor_attribution(
    user_id: int,
    account_id: Optional[int] = None,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Computes risk factor decomposition across 5 key risk dimensions
    and checks compliance against institutional concentration limits.
    """
    analysis = analyze_user_portfolio(user_id, account_id=account_id, db_path=db_path, include_risk_engine=False)
    portfolio_value = float(analysis.get("total_portfolio_value", 0.0))
    allocation = analysis.get("asset_allocation", {})
    sector_alloc = analysis.get("sector_allocation", {})
    holdings = analysis.get("top_holdings", [])
    conc_risk = analysis.get("concentration_risk", {})
    hhi = conc_risk.get("hhi_index", 0.0)

    if portfolio_value <= 0:
        return {
            "status": "EMPTY",
            "message": "Portfolio value is zero or no active holdings found",
            "risk_factors": {},
            "breaches": []
        }

    def _w(d: Dict[str, Any], k: str) -> float:
        val = d.get(k, 0.0)
        if isinstance(val, dict):
            return float(val.get("weight_pct", 0.0))
        return float(val)

    # 1. Equity & Crypto Beta Exposure
    eq_w = _w(allocation, "EQUITY")
    cr_w = _w(allocation, "CRYPTO")
    equity_beta_exposure = round((eq_w * 1.0 + cr_w * 2.5) / 100.0, 2)

    # 2. Sector Concentration Factor (EQUITY ONLY - W13.4-2)
    top_sector_pct = 0.0
    top_sector_name = "N/A"

    for sec, w in sector_alloc.items():
        if sec in ["Unknown", "Unclassified", "N/A"]:
            continue
        weight = float(w.get("weight_pct", 0.0)) if isinstance(w, dict) else float(w)
        if weight > top_sector_pct:
            top_sector_pct = weight
            top_sector_name = sec

    # 3. Single-Asset Concentration Factor
    top_asset_pct = float(conc_risk.get("max_holding_weight_pct", 0.0))
    top_asset_symbol = conc_risk.get("max_holding_symbol") or "N/A"
    for h in holdings:
        w = float(h.get("weight_pct", 0.0)) if isinstance(h, dict) else 0.0
        if w > top_asset_pct:
            top_asset_pct = w
            top_asset_symbol = h.get("symbol", "Asset")

    # 4. Liquidity Risk (% of illiquid assets: physical assets, unlisted or small cap)
    phys_w = _w(allocation, "PHYSICAL_ASSET")
    cash_w = _w(allocation, "CASH")
    liquidity_risk_score = round(max(0.0, 100.0 - (cash_w * 2.0) + (phys_w * 1.5)), 1)

    # 5. Market Regime Volatility Factor
    regime = analysis.get("track_a_convergence", {}).get("dominant_regime", "SIDEWAYS")
    regime_vol_multiplier = 1.3 if "BEAR" in regime.upper() else (0.8 if "BULL" in regime.upper() else 1.0)

    # Risk Factor Attribution % Weights (Summing to 100%)
    raw_factor_scores = {
        "Market Beta Exposure": equity_beta_exposure * 30.0,
        "Single-Stock Concentration": (top_asset_pct / 100.0) * 25.0,
        "Sector Concentration": (top_sector_pct / 100.0) * 20.0,
        "Asset Liquidity Risk": (liquidity_risk_score / 100.0) * 15.0,
        "Macro Regime Volatility": regime_vol_multiplier * 10.0
    }
    total_raw = sum(raw_factor_scores.values()) or 1.0

    factor_attribution = {}
    for factor_name, score in raw_factor_scores.items():
        pct = round((score / total_raw) * 100.0, 2)
        factor_attribution[factor_name] = {
            "contribution_pct": pct,
            "raw_score": round(score, 2)
        }

    # Institutional Concentration Breach Flags
    breaches: List[Dict[str, Any]] = []
    if top_asset_pct > 15.0:
        breaches.append({
            "type": "SINGLE_ASSET_CONCENTRATION",
            "severity": "CRITICAL" if top_asset_pct > 25.0 else "WARNING",
            "message": f"Asset {top_asset_symbol} ({top_asset_pct:.1f}%) exceeds maximum recommended threshold of 15.0%."
        })

    if top_sector_pct > 25.0:
        breaches.append({
            "type": "SECTOR_CONCENTRATION",
            "severity": "CRITICAL" if top_sector_pct > 40.0 else "WARNING",
            "message": f"Sector '{top_sector_name}' ({top_sector_pct:.1f}% dari alokasi saham) exceeds maximum recommended threshold of 25.0%."
        })

    if phys_w > 10.0:
        breaches.append({
            "type": "ILLIQUID_ASSET_EXPOSURE",
            "severity": "WARNING",
            "message": f"Physical/Illiquid assets ({phys_w:.1f}%) exceed 10.0% liquidity guideline."
        })

    return {
        "status": "SUCCESS",
        "portfolio_value": portfolio_value,
        "hhi_index": hhi,
        "factor_attribution": factor_attribution,
        "concentration_limits": {
            "max_single_asset_limit_pct": 15.0,
            "current_top_asset_pct": round(top_asset_pct, 2),
            "top_asset_symbol": top_asset_symbol,
            "max_sector_limit_pct": 25.0,
            "current_top_sector_pct": round(top_sector_pct, 2),
            "top_sector_name": top_sector_name,
            "max_illiquid_limit_pct": 10.0,
            "current_illiquid_pct": round(phys_w, 2)
        },
        "breaches": breaches
    }
