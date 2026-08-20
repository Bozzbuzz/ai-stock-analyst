"""
Stress Scenario Engine (Task W12-2)
Simulates portfolio losses under 5 macroeconomic shock scenarios and 3 historical crisis events.
File: modules/risk_management/stress_scenarios.py
"""

import logging
from typing import Dict, Any, List, Optional
from modules.advisor.portfolio_analyzer import analyze_user_portfolio

logger = logging.getLogger("modules.risk_management.stress_scenarios")

MACRO_SCENARIOS = {
    "MARKET_CRASH": {
        "name": "Market Crash (-30% Equity Shock)",
        "description": "Severe equity market correction driven by global recessionary headwinds.",
        "asset_shocks": {
            "EQUITY": -0.30,
            "CRYPTO": -0.40,
            "BONDS": -0.05,
            "DEPOSIT": 0.00,
            "PHYSICAL_ASSET": -0.10,
            "CASH": 0.00
        }
    },
    "LIQUIDITY_CRISIS": {
        "name": "Global Liquidity Crunch",
        "description": "Credit tightening and liquidity drain leading to synchronized asset fire-sales.",
        "asset_shocks": {
            "EQUITY": -0.20,
            "CRYPTO": -0.35,
            "BONDS": -0.12,
            "DEPOSIT": -0.02,
            "PHYSICAL_ASSET": -0.15,
            "CASH": 0.00
        }
    },
    "INFLATION_SPIKE": {
        "name": "Stagflation & Commodity Spike",
        "description": "Surging inflation eroding real returns, pressuring valuations while commodities outperform.",
        "asset_shocks": {
            "EQUITY": -0.15,
            "CRYPTO": -0.10,
            "BONDS": -0.18,
            "DEPOSIT": -0.05,
            "PHYSICAL_ASSET": 0.15,
            "CASH": -0.04
        }
    },
    "GEOPOLITICAL_EVENT": {
        "name": "Geopolitical Escalation",
        "description": "Regional military conflict triggering risk-off sentiment and flight to safe haven assets.",
        "asset_shocks": {
            "EQUITY": -0.25,
            "CRYPTO": -0.28,
            "BONDS": -0.02,
            "DEPOSIT": 0.00,
            "PHYSICAL_ASSET": 0.12,
            "CASH": 0.00
        }
    },
    "INTEREST_RATE_SHOCK": {
        "name": "Interest Rate Shock (+300bps)",
        "description": "Aggressive central bank rate hikes compressing bond yields and equity discount multiples.",
        "asset_shocks": {
            "EQUITY": -0.18,
            "CRYPTO": -0.22,
            "BONDS": -0.20,
            "DEPOSIT": 0.02,
            "PHYSICAL_ASSET": -0.08,
            "CASH": 0.03
        }
    }
}

HISTORICAL_SCENARIOS = {
    "COVID_19_CRASH_2020": {
        "name": "COVID-19 Flash Crash (March 2020)",
        "period": "Feb 2020 - Mar 2020",
        "description": "Global pandemic lockdown trigger causing rapid equity liquidation and flight to cash.",
        "asset_shocks": {
            "EQUITY": -0.375,
            "CRYPTO": -0.500,
            "BONDS": -0.060,
            "DEPOSIT": 0.000,
            "PHYSICAL_ASSET": -0.050,
            "CASH": 0.000
        }
    },
    "TECH_SELLOFF_INFLATION_2022": {
        "name": "Tech Selloff & Crypto Winter (2022)",
        "period": "Jan 2022 - Nov 2022",
        "description": "High inflation and quantitative tightening triggering severe crypto winter and tech multiple compression.",
        "asset_shocks": {
            "EQUITY": -0.250,
            "CRYPTO": -0.650,
            "BONDS": -0.150,
            "DEPOSIT": 0.010,
            "PHYSICAL_ASSET": 0.020,
            "CASH": 0.000
        }
    },
    "BANKING_CRISIS_2023": {
        "name": "Regional Banking Crisis (March 2023)",
        "period": "Mar 2023 - May 2023",
        "description": "Banking liquidity scare and bond portfolio duration mismatches impacting financial sector.",
        "asset_shocks": {
            "EQUITY": -0.120,
            "CRYPTO": 0.150,  # Crypto rallied during US banking stress
            "BONDS": -0.030,
            "DEPOSIT": 0.000,
            "PHYSICAL_ASSET": 0.080,
            "CASH": 0.000
        }
    }
}


def _simulate_scenario(
    scenario_key: str,
    scenario_info: Dict[str, Any],
    allocation: Dict[str, Any],
    total_portfolio_value: float
) -> Dict[str, Any]:
    """Applies scenario asset shocks to the portfolio allocation."""
    asset_shocks = scenario_info.get("asset_shocks", {})
    
    asset_impacts: Dict[str, Any] = {}
    total_projected_loss = 0.0

    for cls_name, info in allocation.items():
        if isinstance(info, dict):
            val = float(info.get("value", 0.0))
        else:
            val = round(total_portfolio_value * (float(info) / 100.0), 2)

        shock = float(asset_shocks.get(cls_name, -0.10))
        projected_pnl = val * shock
        remaining_val = val + projected_pnl

        if projected_pnl < 0:
            total_projected_loss += abs(projected_pnl)

        asset_impacts[cls_name] = {
            "initial_value": round(val, 2),
            "shock_pct": round(shock * 100, 2),
            "projected_pnl": round(projected_pnl, 2),
            "projected_value": round(remaining_val, 2)
        }

    loss_pct = (total_projected_loss / total_portfolio_value) if total_portfolio_value > 0 else 0.0
    projected_total_value = max(0.0, total_portfolio_value - total_projected_loss)

    # Determine resilience rating
    if loss_pct <= 0.10:
        resilience = "STRONG (Low Vulnerability)"
    elif loss_pct <= 0.20:
        resilience = "MODERATE (Standard Market Downside)"
    else:
        resilience = "HIGH VULNERABILITY (Significant Downside)"

    return {
        "scenario_key": scenario_key,
        "name": scenario_info.get("name"),
        "description": scenario_info.get("description"),
        "period": scenario_info.get("period"),
        "projected_loss_amount": round(total_projected_loss, 2),
        "projected_loss_pct": round(loss_pct * 100, 2),
        "projected_portfolio_value": round(projected_total_value, 2),
        "resilience_rating": resilience,
        "asset_breakdown": asset_impacts
    }


def run_macro_stress_tests(
    user_id: int,
    account_id: Optional[int] = None,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """Runs 5 macro stress scenarios against current portfolio."""
    analysis = analyze_user_portfolio(user_id, account_id=account_id, db_path=db_path, include_risk_engine=False)
    portfolio_value = float(analysis.get("total_portfolio_value", 0.0))
    allocation = analysis.get("asset_allocation", {})

    if portfolio_value <= 0 or not allocation:
        return {
            "status": "EMPTY",
            "message": "No active portfolio assets available for stress testing",
            "scenarios": []
        }

    results = []
    for key, scenario in MACRO_SCENARIOS.items():
        res = _simulate_scenario(key, scenario, allocation, portfolio_value)
        results.append(res)

    # Sort scenarios by severity (highest loss % first)
    results.sort(key=lambda x: x["projected_loss_pct"], reverse=True)

    worst_case = results[0] if results else None

    return {
        "status": "SUCCESS",
        "portfolio_value": portfolio_value,
        "worst_case_scenario": worst_case.get("name") if worst_case else None,
        "worst_case_loss_pct": worst_case.get("projected_loss_pct") if worst_case else 0.0,
        "worst_case_loss_amount": worst_case.get("projected_loss_amount") if worst_case else 0.0,
        "scenarios": results
    }


def run_historical_stress_tests(
    user_id: int,
    account_id: Optional[int] = None,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """Runs 3 historical crisis scenarios (2020 COVID, 2022 Tech Selloff, 2023 Banking)."""
    analysis = analyze_user_portfolio(user_id, account_id=account_id, db_path=db_path, include_risk_engine=False)
    portfolio_value = float(analysis.get("total_portfolio_value", 0.0))
    allocation = analysis.get("asset_allocation", {})

    if portfolio_value <= 0 or not allocation:
        return {
            "status": "EMPTY",
            "message": "No active portfolio assets available for historical stress testing",
            "scenarios": []
        }

    results = []
    for key, scenario in HISTORICAL_SCENARIOS.items():
        res = _simulate_scenario(key, scenario, allocation, portfolio_value)
        results.append(res)

    results.sort(key=lambda x: x["projected_loss_pct"], reverse=True)

    return {
        "status": "SUCCESS",
        "portfolio_value": portfolio_value,
        "scenarios": results
    }
