"""
Risk Alerting & Monitoring System (Task W12-6)
Evaluates real-time portfolio risk exposures and generates actionable alerts for downside anomalies.
File: modules/risk_management/alerts.py
"""

import logging
from typing import Dict, Any, List, Optional

from modules.risk_management.var_engine import calculate_portfolio_var
from modules.risk_management.drawdown_analysis import analyze_portfolio_drawdown
from modules.risk_management.correlation_risk import calculate_correlation_risk_metrics
from modules.risk_management.risk_attribution import calculate_risk_factor_attribution

logger = logging.getLogger("modules.risk_management.alerts")


def check_risk_alerts(
    user_id: int,
    account_id: Optional[int] = None,
    var_threshold_pct: float = 3.0,
    drawdown_threshold_pct: float = 15.0,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Evaluates multi-factor risk boundaries and compiles unified alert status.
    """
    alerts: List[Dict[str, Any]] = []

    # 1. VaR & Expected Shortfall Check
    var_data = calculate_portfolio_var(user_id, account_id=account_id, db_path=db_path)
    if var_data.get("status") == "SUCCESS":
        var_pct = var_data["metrics"].get("historical_var_95_daily_pct", 0.0)
        es_pct = var_data["metrics"].get("expected_shortfall_95_pct", 0.0)

        if var_pct >= var_threshold_pct:
            alerts.append({
                "id": "VAR_LIMIT_EXCEEDED",
                "category": "MARKET_RISK",
                "severity": "CRITICAL" if var_pct >= (var_threshold_pct * 1.5) else "WARNING",
                "title": f"High 95% Daily VaR ({var_pct:.2f}%)",
                "message": f"Daily Value at Risk ({var_pct:.2f}%) exceeds your configured limit of {var_threshold_pct:.2f}%. Expected shortfall in tail events is {es_pct:.2f}%.",
                "action": "Consider rebalancing high-beta equities into defensive deposits or cash."
            })

    # 2. Drawdown Check
    dd_data = analyze_portfolio_drawdown(user_id, account_id=account_id, db_path=db_path)
    if dd_data.get("status") == "SUCCESS":
        cur_dd = dd_data.get("current_drawdown_state", {}).get("current_drawdown_pct", 0.0)
        max_dd = dd_data.get("max_drawdown", {}).get("mdd_pct", 0.0)

        if cur_dd >= drawdown_threshold_pct:
            alerts.append({
                "id": "ACTIVE_DRAWDOWN_WARNING",
                "category": "DRAWDOWN",
                "severity": "CRITICAL" if cur_dd >= (drawdown_threshold_pct * 1.5) else "WARNING",
                "title": f"Active Drawdown at -{cur_dd:.1f}%",
                "message": f"The portfolio is currently {cur_dd:.1f}% below its previous peak value.",
                "action": "Review stop-loss positions and avoid adding margin to underwater assets."
            })
        elif max_dd >= (drawdown_threshold_pct * 1.5):
            alerts.append({
                "id": "HISTORICAL_DRAWDOWN_ALERT",
                "category": "DRAWDOWN",
                "severity": "INFO",
                "title": f"Historical Max Drawdown reached -{max_dd:.1f}%",
                "message": f"Max historical peak-to-trough drop is {max_dd:.1f}%.",
                "action": "Ensure cash reserves are adequate during high-volatility regimes."
            })

    # 3. Correlation Breakdown Check
    corr_data = calculate_correlation_risk_metrics(user_id, account_id=account_id, db_path=db_path)
    if corr_data.get("status") == "SUCCESS":
        if corr_data.get("metrics", {}).get("correlation_breakdown_flag"):
            spike = corr_data["metrics"].get("correlation_spike_pct", 0.0)
            alerts.append({
                "id": "CORRELATION_BREAKDOWN",
                "category": "SYSTEMIC_RISK",
                "severity": "WARNING",
                "title": "Tail Correlation Breakdown Detected",
                "message": f"Pairwise correlation spikes by +{spike:.1f}% during market drawdowns, significantly diminishing diversification benefits.",
                "action": "Add non-correlated assets (e.g., Physical Gold or Bank Deposits) to maintain diversification."
            })

    # 4. Concentration Breaches
    attr_data = calculate_risk_factor_attribution(user_id, account_id=account_id, db_path=db_path)
    if attr_data.get("status") == "SUCCESS":
        for b in attr_data.get("breaches", []):
            alerts.append({
                "id": b["type"],
                "category": "CONCENTRATION",
                "severity": b["severity"],
                "title": f"Limit Breach: {b['type'].replace('_', ' ').title()}",
                "message": b["message"],
                "action": "Trim position or reallocate new funds into underweight sectors."
            })

    # Overall Health Score (100 minus severity deductions)
    deductions = {
        "CRITICAL": 25,
        "WARNING": 10,
        "INFO": 2
    }
    total_deduction = sum(deductions.get(a["severity"], 5) for a in alerts)
    portfolio_health_score = max(10, 100 - total_deduction)

    return {
        "status": "SUCCESS",
        "portfolio_health_score": portfolio_health_score,
        "active_alerts_count": len(alerts),
        "critical_count": sum(1 for a in alerts if a["severity"] == "CRITICAL"),
        "warning_count": sum(1 for a in alerts if a["severity"] == "WARNING"),
        "alerts": alerts
    }
