"""
Risk Management & Portfolio Stress Testing Module (Task W-V12)
Provides VaR/ES, stress scenarios, drawdown analysis, correlation breakdown, risk factor attribution, and alerting.
"""

from .var_engine import calculate_portfolio_var, calculate_marginal_var
from .stress_scenarios import run_macro_stress_tests, run_historical_stress_tests
from .drawdown_analysis import analyze_portfolio_drawdown
from .correlation_risk import calculate_correlation_risk_metrics
from .risk_attribution import calculate_risk_factor_attribution
from .alerts import check_risk_alerts

__all__ = [
    "calculate_portfolio_var",
    "calculate_marginal_var",
    "run_macro_stress_tests",
    "run_historical_stress_tests",
    "analyze_portfolio_drawdown",
    "calculate_correlation_risk_metrics",
    "calculate_risk_factor_attribution",
    "check_risk_alerts"
]
