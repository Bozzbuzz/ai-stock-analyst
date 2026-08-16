"""
Benchmark Comparison Engine (Task W10.5-6)
Compares equities portfolio performance against the Indonesian Composite Index (IHSG / ^JKSE).
Reuses existing market regime data without modifying modules/market_regime.py.
File: modules/performance/benchmark.py
"""

import logging
from typing import Dict, Any, List, Optional
from modules.market_regime import calculate_market_regime

logger = logging.getLogger("modules.performance.benchmark")


def compare_portfolio_vs_benchmark(
    portfolio_return_pct: float,
    benchmark_override_return_pct: Optional[float] = None,
    holdings: Optional[List[Dict[str, Any]]] = None
) -> Dict[str, Any]:
    """
    Compares portfolio equity return against the IHSG benchmark.
    Calculates Alpha, Outperformance status, and market regime context.
    """
    regime_data = calculate_market_regime()
    ihsg_price = regime_data.get("ihsg_price", 0.0)
    market_regime = regime_data.get("market_regime", "SIDEWAYS / RECOVERY")

    # If explicit benchmark return is provided (e.g. from historical window), use it;
    # otherwise calculate a proxy from market regime strength/score or EMA divergence
    if benchmark_override_return_pct is not None:
        benchmark_return = round(float(benchmark_override_return_pct), 2)
    else:
        # Default benchmark return context based on IHSG vs EMA200
        ema200 = regime_data.get("ihsg_ema200", 0.0)
        if ema200 > 0 and ihsg_price > 0:
            benchmark_return = round(((ihsg_price - ema200) / ema200) * 100, 2)
        else:
            benchmark_return = 0.0

    port_ret = round(float(portfolio_return_pct), 2)
    alpha = round(port_ret - benchmark_return, 2)
    outperforming = alpha > 0

    return {
        "benchmark_symbol": "^JKSE",
        "benchmark_name": "IHSG (Indeks Harga Saham Gabungan)",
        "benchmark_price": ihsg_price,
        "market_regime": market_regime,
        "portfolio_return_pct": port_ret,
        "benchmark_return_pct": benchmark_return,
        "alpha": alpha,
        "outperforming": outperforming,
        "summary": (
            f"Portfolio outperforming IHSG by +{alpha}% (Alpha: +{alpha}%)"
            if outperforming
            else f"Portfolio underperforming IHSG by {alpha}% (Alpha: {alpha}%)"
        )
    }


def compare_holdings_vs_benchmark(
    holdings: List[Dict[str, Any]],
    benchmark_override_return_pct: Optional[float] = None
) -> Dict[str, Any]:
    """
    Computes weighted return across equities holdings and compares against IHSG benchmark.
    """
    total_val = sum(float(h.get("current_value", 0.0)) for h in holdings)
    if total_val <= 0:
        return compare_portfolio_vs_benchmark(0.0, benchmark_override_return_pct=benchmark_override_return_pct)

    weighted_return = sum(
        float(h.get("unrealized_pnl_pct", 0.0)) * (float(h.get("current_value", 0.0)) / total_val)
        for h in holdings
    )
    return compare_portfolio_vs_benchmark(weighted_return, benchmark_override_return_pct=benchmark_override_return_pct, holdings=holdings)
