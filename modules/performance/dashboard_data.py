"""
Performance Dashboard Engine (Task W10.5-5)
Generates 8 core metrics across 6 standard financial time horizons:
(Daily, Weekly, Monthly, YTD, 1 Year, Since Inception).
File: modules/performance/dashboard_data.py
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional, List
from database.db import get_db_connection
from modules.portfolio_core.account import get_user_accounts, get_account_by_id
from modules.portfolio_core.pnl_engine import calculate_user_portfolio_summary, calculate_account_pnl
from modules.portfolio_core.snapshot_engine import get_portfolio_snapshots

logger = logging.getLogger("modules.performance.dashboard_data")

VALID_PERIODS = ["DAILY", "WEEKLY", "MONTHLY", "YTD", "1_YEAR", "SINCE_INCEPTION", "ALL"]


def _get_period_start_date(period: str) -> Optional[datetime]:
    """Computes the starting datetime boundary for a given period."""
    now = datetime.now()
    norm_period = period.upper().strip()

    if norm_period in ("DAILY", "1D"):
        return now - timedelta(days=1)
    elif norm_period in ("WEEKLY", "1W", "7D"):
        return now - timedelta(days=7)
    elif norm_period in ("MONTHLY", "1M", "30D"):
        return now - timedelta(days=30)
    elif norm_period == "YTD":
        return datetime(now.year, 1, 1)
    elif norm_period in ("1_YEAR", "1Y", "365D"):
        return now - timedelta(days=365)
    elif norm_period in ("SINCE_INCEPTION", "ALL"):
        return None
    return None


def get_performance_dashboard(
    user_id: int,
    account_id: Optional[int] = None,
    period: str = "SINCE_INCEPTION",
    cost_method: str = "AVERAGE",
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Builds the performance metrics payload for the portfolio dashboard.
    Returns 8 essential metrics tailored to the requested period.
    """
    norm_period = period.upper().strip()
    if norm_period not in VALID_PERIODS and not any(norm_period.startswith(p) for p in ("1D", "1W", "1M", "1Y")):
        norm_period = "SINCE_INCEPTION"

    start_dt = _get_period_start_date(norm_period)

    # 1. Base Portfolio State
    if account_id:
        pnl_data = calculate_account_pnl(account_id, cost_method=cost_method, db_path=db_path)
        portfolio_value = float(pnl_data["total_account_value"])
        cash = float(pnl_data["cash_balance"])
        unrealized_pnl = float(pnl_data["total_unrealized_pnl"])
        cost_basis = float(pnl_data["total_cost_basis"])
    else:
        summary = calculate_user_portfolio_summary(user_id, cost_method=cost_method, db_path=db_path)
        portfolio_value = float(summary["total_portfolio_value"])
        cash = float(summary["total_cash"])
        unrealized_pnl = float(summary["total_unrealized_pnl"])
        cost_basis = float(summary["total_cost_basis"])

    # 2. Query transactions within period
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        query = """
            SELECT t.* FROM transactions t
            JOIN accounts a ON t.account_id = a.id
            WHERE a.user_id = ?
        """
        params: List[Any] = [user_id]

        if account_id:
            query += " AND t.account_id = ?"
            params.append(account_id)

        if start_dt:
            query += " AND t.transaction_date >= ?"
            params.append(start_dt.strftime("%Y-%m-%d %H:%M:%S"))

        query += " ORDER BY t.transaction_date ASC"
        cursor.execute(query, params)
        period_txs = [dict(r) for r in cursor.fetchall()]

        # Query all-time deposits/withdrawals to determine invested capital accurately
        cap_query = """
            SELECT t.transaction_type, SUM(t.amount) as total_amt
            FROM transactions t
            JOIN accounts a ON t.account_id = a.id
            WHERE a.user_id = ?
        """
        cap_params: List[Any] = [user_id]
        if account_id:
            cap_query += " AND t.account_id = ?"
            cap_params.append(account_id)
        cap_query += " AND t.transaction_type IN ('DEPOSIT', 'WITHDRAWAL') GROUP BY t.transaction_type"
        cursor.execute(cap_query, cap_params)
        cap_rows = cursor.fetchall()
        
        deposits = sum(r["total_amt"] for r in cap_rows if r["transaction_type"] == "DEPOSIT")
        withdrawals = sum(r["total_amt"] for r in cap_rows if r["transaction_type"] == "WITHDRAWAL")
        net_deposits = deposits - withdrawals
        invested_capital = net_deposits if net_deposits > 0 else (cost_basis + cash)

    finally:
        conn.close()

    # 3. Aggregate period flow metrics
    period_dividend = 0.0
    period_interest = 0.0
    period_coupon = 0.0
    period_fees = 0.0
    period_tax = 0.0

    for tx in period_txs:
        ttype = str(tx.get("transaction_type", "")).upper()
        amt = float(tx.get("amount", 0.0))
        fee = float(tx.get("fee", 0.0))
        tax_amt = float(tx.get("tax", 0.0))

        period_fees += fee
        period_tax += tax_amt

        if ttype == "DIVIDEND":
            period_dividend += amt
        elif ttype == "INTEREST":
            period_interest += amt
        elif ttype == "COUPON":
            period_coupon += amt
        elif ttype == "FEE":
            period_fees += amt
        elif ttype == "TAX":
            period_tax += amt

    # Realized P&L in period: If since inception, use total realized P&L; otherwise calculate from period SELLs
    if norm_period in ("SINCE_INCEPTION", "ALL"):
        realized_pnl = float(pnl_data["total_realized_pnl"] if account_id else summary["total_realized_pnl"])
    else:
        # Sum realized P&L for sells occurring in period
        realized_pnl = 0.0
        for tx in period_txs:
            if tx.get("transaction_type") == "SELL":
                sell_qty = float(tx.get("quantity", 0.0))
                sell_price = float(tx.get("price", 0.0))
                sell_fee = float(tx.get("fee", 0.0))
                cost_est = float(tx.get("notes", "").split("Cost: ")[-1].split()[0]) if "Cost: " in str(tx.get("notes", "")) else 0.0
                if cost_est > 0:
                    realized_pnl += (sell_qty * sell_price - sell_fee - (sell_qty * cost_est))

    # Total Return for period
    capital_gain = unrealized_pnl + realized_pnl
    total_return = capital_gain + period_dividend + period_interest + period_coupon - period_fees - period_tax
    total_return_pct = round((total_return / invested_capital) * 100, 2) if invested_capital > 0 else 0.0

    return {
        "user_id": user_id,
        "account_id": account_id,
        "period": norm_period,
        "start_date": start_dt.strftime("%Y-%m-%d") if start_dt else "SINCE_INCEPTION",
        "portfolio_value": round(portfolio_value, 2),
        "invested_capital": round(invested_capital, 2),
        "cash": round(cash, 2),
        "unrealized_pnl": round(unrealized_pnl, 2),
        "realized_pnl": round(realized_pnl, 2),
        "dividend": round(period_dividend, 2),
        "interest": round(period_interest, 2),
        "coupon": round(period_coupon, 2),
        "fees": round(period_fees, 2),
        "tax": round(period_tax, 2),
        "total_return": round(total_return, 2),
        "total_return_pct": total_return_pct
    }
