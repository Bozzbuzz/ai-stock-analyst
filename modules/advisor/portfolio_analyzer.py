"""
Portfolio Analysis & Multi-Asset Intelligence Engine (Task W11.5-2)
Combines Track B user holdings & transactions with Track A enriched data
(Fair Value, Technical Score, Market Regime, Risk Score) to compute 10+ verified metrics.
File: modules/advisor/portfolio_analyzer.py
"""

import logging
from typing import Dict, Any, List, Optional
from database.db import get_db_connection
from modules.portfolio_core.account import get_user_accounts, get_cash_balance
from modules.portfolio_core.holdings_engine import get_account_holdings
from modules.portfolio_core.equity_enricher import enrich_equity_holding
from modules.portfolio import resolve_sector

logger = logging.getLogger("modules.advisor.portfolio_analyzer")


def analyze_user_portfolio(
    user_id: int,
    account_id: Optional[int] = None,
    db_path: Optional[str] = None,
    include_risk_engine: bool = True
) -> Dict[str, Any]:
    """
    Performs comprehensive multi-asset portfolio analytics and risk screening.
    Generates 10+ metrics including asset allocation, sector weights, concentration risk (HHI),
    and Track A convergence (Fair Value deviation, weighted scores, regime distribution).
    """
    accounts = get_user_accounts(user_id, active_only=True, db_path=db_path)
    if account_id:
        accounts = [acc for acc in accounts if acc["id"] == account_id]

    if not accounts:
        return {
            "status": "EMPTY",
            "message": "No active accounts found for user",
            "total_portfolio_value": 0.0,
            "total_cash": 0.0,
            "metrics": {}
        }

    all_holdings: List[Dict[str, Any]] = []
    total_cash = 0.0
    asset_class_values: Dict[str, float] = {}

    for acc in accounts:
        acc_id = acc["id"]
        acc_type = acc.get("account_type", "EQUITY_BROKER")
        
        # Cash
        cash = get_cash_balance(acc_id, db_path=db_path)
        total_cash += cash
        asset_class_values["CASH"] = asset_class_values.get("CASH", 0.0) + cash

        # Holdings
        h_list = get_account_holdings(acc_id, db_path=db_path)
        for h in h_list:
            # Map asset class from account type
            h_class = "EQUITY"
            physical_subcategory = None
            if acc_type == "CRYPTO_EXCHANGE":
                h_class = "CRYPTO"
            elif acc_type == "BANK_DEPOSIT":
                h_class = "DEPOSIT"
            elif acc_type == "PHYSICAL_ASSET":
                # W-V18: keep the blended "PHYSICAL_ASSET" bucket for allocation/risk logic
                # (unchanged, per Track A risk_management assumptions), but retain the granular
                # DB asset_class (PROPERTY/VEHICLE/COMMODITY) separately for UI display only.
                physical_subcategory = h.get("asset_class")
                h_class = "PHYSICAL_ASSET"

            h["asset_class"] = h_class
            h["physical_subcategory"] = physical_subcategory
            h["account_name"] = acc.get("institution_name", "Account")

            # Enrich Equities with Track A intelligence
            if h_class == "EQUITY":
                enrich_equity_holding(h)
                intel = h.get("intelligence") or {}
                h["fair_value"] = intel.get("intrinsic_value")
                h["technical_score"] = intel.get("smart_score")
                h["market_regime"] = intel.get("market_regime")
                h["sector"] = h.get("sector") or intel.get("sector") or resolve_sector(h.get("symbol", ""))

            val = float(h.get("current_value", 0.0))
            asset_class_values[h_class] = asset_class_values.get(h_class, 0.0) + val
            all_holdings.append(h)

    total_holdings_value = sum(float(h.get("current_value", 0.0)) for h in all_holdings)
    total_portfolio_value = total_holdings_value + total_cash

    # 1. Asset Class Allocation (%)
    asset_allocation: Dict[str, float] = {}
    if total_portfolio_value > 0:
        for acls, aval in asset_class_values.items():
            asset_allocation[acls] = round((aval / total_portfolio_value) * 100, 2)

    # 2. Sector Allocation for Equities (%) - Scoped to Equity Only (W13.4-2)
    sector_values: Dict[str, float] = {}
    total_equity_value = sum(float(h.get("current_value", 0.0)) for h in all_holdings if h.get("asset_class") == "EQUITY")
    for h in all_holdings:
        if h.get("asset_class") == "EQUITY":
            sec = h.get("sector") or "Unclassified"
            val = float(h.get("current_value", 0.0))
            sector_values[sec] = sector_values.get(sec, 0.0) + val

    sector_allocation: Dict[str, float] = {}
    if total_equity_value > 0:
        for sec, sval in sector_values.items():
            sector_allocation[sec] = round((sval / total_equity_value) * 100, 2)

    # 3. Holding Weights & Concentration Risk (HHI)
    holding_weights: List[Dict[str, Any]] = []
    hhi_index = 0.0
    max_weight = 0.0
    max_weight_symbol = None

    for h in all_holdings:
        val = float(h.get("current_value", 0.0))
        weight_pct = round((val / total_portfolio_value) * 100, 2) if total_portfolio_value > 0 else 0.0
        hhi_index += (weight_pct ** 2)
        if weight_pct > max_weight:
            max_weight = weight_pct
            max_weight_symbol = h.get("symbol")

        holding_weights.append({
            "symbol": h.get("symbol"),
            "name": h.get("name") or h.get("symbol"),
            "asset_class": h.get("asset_class"),
            "physical_subcategory": h.get("physical_subcategory"),
            "last_valued_at": h.get("last_valued_at"),
            "quantity": float(h.get("quantity", 1.0)),
            "sector": h.get("sector"),
            "current_value": val,
            "weight_pct": weight_pct,
            "unrealized_pnl": float(h.get("unrealized_pnl", 0.0)),
            "fair_value": h.get("fair_value"),
            "technical_score": h.get("technical_score"),
            "market_regime": h.get("market_regime")
        })

    holding_weights.sort(key=lambda x: x["weight_pct"], reverse=True)

    # 4. Weighted Track A Convergence Metrics
    weighted_fv_upside_sum = 0.0
    weighted_tech_score_sum = 0.0
    weighted_fund_score_sum = 0.0
    equity_total_val = sum(h["current_value"] for h in holding_weights if h["asset_class"] == "EQUITY")

    regime_dist: Dict[str, int] = {"BULLISH": 0, "SIDEWAYS": 0, "BEARISH": 0, "RECOVERY": 0, "UNKNOWN": 0}

    for hw in holding_weights:
        if hw["asset_class"] == "EQUITY":
            w = hw["current_value"] / equity_total_val if equity_total_val > 0 else 0.0
            
            # Fair Value upside
            fv = hw.get("fair_value")
            cur_price = hw.get("current_value") / (float(hw.get("quantity", 1.0)) or 1.0)
            if fv and fv > 0 and cur_price > 0:
                upside = ((fv - cur_price) / cur_price) * 100.0
                weighted_fv_upside_sum += w * upside

            # Scores
            ts = hw.get("technical_score")
            if ts is not None:
                weighted_tech_score_sum += w * float(ts)

            # Regime
            reg = hw.get("market_regime") or "UNKNOWN"
            regime_dist[reg] = regime_dist.get(reg, 0) + 1

    # 5. Risk Alerts Screening
    risk_alerts: List[Dict[str, str]] = []
    if max_weight > 25.0:
        risk_alerts.append({
            "type": "CONCENTRATION_RISK",
            "severity": "HIGH",
            "message": f"High concentration in {max_weight_symbol} ({max_weight}% of portfolio). Consider trimming to under 20%."
        })
    elif max_weight > 15.0:
        risk_alerts.append({
            "type": "CONCENTRATION_RISK",
            "severity": "MEDIUM",
            "message": f"Moderate concentration in {max_weight_symbol} ({max_weight}% of portfolio)."
        })

    cash_ratio = round((total_cash / total_portfolio_value) * 100, 2) if total_portfolio_value > 0 else 0.0
    if cash_ratio < 5.0 and total_portfolio_value > 0:
        risk_alerts.append({
            "type": "LIQUIDITY_RISK",
            "severity": "MEDIUM",
            "message": f"Low cash reserve ({cash_ratio}%). Recommended minimum buffer is 5-10%."
        })

    # 6. Risk Engine W-V12 & Return Metrics W-V13 Integration
    risk_engine_summary: Dict[str, Any] = {}
    if include_risk_engine:
        try:
            from modules.risk_management.var_engine import calculate_portfolio_var
            from modules.risk_management.alerts import check_risk_alerts
            var_data = calculate_portfolio_var(user_id, account_id=account_id, db_path=db_path)
            alerts_data = check_risk_alerts(user_id, account_id=account_id, db_path=db_path)
            if var_data.get("status") == "SUCCESS":
                metrics = var_data.get("metrics", {})
                risk_engine_summary = {
                    "var_95_daily_pct": metrics.get("historical_var_95_daily_pct", 0.0),
                    "es_95_pct": metrics.get("expected_shortfall_95_pct", 0.0),
                    "annualized_var_95_pct": metrics.get("annualized_var_95_pct", 0.0),
                    "risk_alerts": alerts_data.get("alerts", [])
                }
        except Exception as e:
            logger.warning(f"Error fetching W-V12 Risk Engine summary in analyzer: {e}")

    returns_summary: Dict[str, float] = {"twr_pct": 0.0, "xirr_pct": 0.0}
    try:
        from modules.performance.return_metrics import calculate_user_return_metrics
        ret_data = calculate_user_return_metrics(user_id, db_path=db_path)
        if ret_data.get("has_valid_metrics"):
            returns_summary["twr_pct"] = ret_data.get("twr_pct", 0.0)
            returns_summary["xirr_pct"] = ret_data.get("xirr_pct", 0.0)
    except Exception as e:
        logger.warning(f"Error fetching return metrics in analyzer: {e}")

    # W-V19 Net Worth Intelligence: Liabilities & Net Worth calculation
    total_liabilities = 0.0
    total_monthly_payments = 0.0
    try:
        from modules.portfolio_core.liability_engine import (
            get_total_liabilities_for_user,
            get_total_monthly_payments_for_user,
        )
        total_liabilities = get_total_liabilities_for_user(user_id, db_path=db_path)
        total_monthly_payments = get_total_monthly_payments_for_user(user_id, db_path=db_path)
    except Exception as e:
        logger.warning(f"Error calculating total liabilities in analyzer: {e}")

    net_worth = total_portfolio_value - total_liabilities

    # W-V20 Net Worth Intelligence: 10-Year Future Value Net Worth Projection
    projected_net_worth_10y = net_worth
    try:
        from modules.portfolio_core.future_value_engine import get_portfolio_net_worth_projection
        proj = get_portfolio_net_worth_projection(user_id, years=10, db_path=db_path)
        projected_net_worth_10y = proj.get("projected_net_worth", net_worth)
    except Exception as e:
        logger.warning(f"Error calculating 10Y net worth projection in analyzer: {e}")

    return {
        "status": "SUCCESS",
        "user_id": user_id,
        "total_portfolio_value": round(total_portfolio_value, 2),
        "total_holdings_value": round(total_holdings_value, 2),
        "total_cash_balance": round(total_cash, 2),
        "total_liabilities": round(total_liabilities, 2),
        "net_worth": round(net_worth, 2),
        "projected_net_worth_10y": round(projected_net_worth_10y, 2),
        "total_monthly_payments": round(total_monthly_payments, 2),
        "cash_ratio_pct": cash_ratio,
        "holdings_count": len(all_holdings),
        "asset_allocation": asset_allocation,
        "sector_allocation": sector_allocation,
        "concentration_risk": {
            "max_holding_symbol": max_weight_symbol,
            "max_holding_weight_pct": max_weight,
            "is_overconcentrated": max_weight > 20.0,
            "hhi_index": round(hhi_index, 2)
        },
        "track_a_metrics": {
            "weighted_fair_value_upside_pct": round(weighted_fv_upside_sum, 2),
            "weighted_technical_score": round(weighted_tech_score_sum, 2),
            "market_regime_distribution": regime_dist
        },
        "top_holdings": holding_weights,
        "risk_alerts": risk_alerts,
        "risk_engine": risk_engine_summary,
        "return_metrics": returns_summary
    }

