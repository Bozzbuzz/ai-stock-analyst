"""
Return Metrics Calculation Engine (W-V13 P1)
Calculates:
1. Money-Weighted Return / XIRR (Annualized internal rate of return based on external cash flows)
2. Time-Weighted Return / TWR (Geometric linking of sub-period returns eliminating cash flow timing bias)
File: modules/performance/return_metrics.py
"""

import logging
import datetime
from typing import Dict, Any, List, Optional, Tuple
from database.db import get_db_connection
from modules.portfolio_core.account import get_user_accounts
from modules.portfolio_core.snapshot_engine import get_portfolio_snapshots
from modules.portfolio_core.pnl_engine import calculate_user_portfolio_summary

logger = logging.getLogger("modules.performance.return_metrics")


def solve_xirr(cash_flows: List[Tuple[datetime.date, float]], tol: float = 1e-6, max_iter: int = 200) -> Optional[float]:
    """
    Solves XIRR (annualized rate of return) for a given series of dated cash flows.
    cash_flows format: [(datetime.date(YYYY, MM, DD), float_amount), ...]
    Formula: sum( C_i / (1 + r)^((d_i - d_0)/365.0) ) = 0
    Returns decimal rate r (e.g., 0.125 for 12.5%) or None if unsolvable.
    """
    if not cash_flows or len(cash_flows) < 2:
        return None

    # Sort cash flows by date
    sorted_cfs = sorted(cash_flows, key=lambda x: x[0])
    
    # Must have at least one negative and at least one positive cash flow
    amounts = [cf[1] for cf in sorted_cfs]
    has_negative = any(a < -1e-6 for a in amounts)
    has_positive = any(a > 1e-6 for a in amounts)
    if not (has_negative and has_positive):
        return None

    d0 = sorted_cfs[0][0]
    days = [(cf[0] - d0).days for cf in sorted_cfs]
    
    # If all dates are the same day (duration = 0 days), cannot annualize meaningfully
    if days[-1] == 0:
        total_inflow = sum(cf[1] for cf in sorted_cfs if cf[1] > 0)
        total_outflow = abs(sum(cf[1] for cf in sorted_cfs if cf[1] < 0))
        return (total_inflow - total_outflow) / total_outflow if total_outflow > 0 else 0.0

    def npv(r: float) -> float:
        if r <= -1.0:
            return float('inf')
        val = 0.0
        for i, amt in enumerate(amounts):
            t = days[i] / 365.0
            val += amt / ((1.0 + r) ** t)
        return val

    def npv_prime(r: float) -> float:
        if r <= -1.0:
            return float('inf')
        val = 0.0
        for i, amt in enumerate(amounts):
            t = days[i] / 365.0
            val += -t * amt / ((1.0 + r) ** (t + 1.0))
        return val

    # Try Newton-Raphson first
    r = 0.1  # Initial guess 10%
    for _ in range(max_iter):
        f = npv(r)
        f_prime = npv_prime(r)
        if abs(f_prime) < 1e-12:
            break
        r_new = r - f / f_prime
        if r_new <= -0.9999:
            r_new = (r - 0.9999) / 2.0
        if abs(r_new - r) < tol:
            return r_new
        r = r_new

    # Fallback to Bisection method in range [-0.999, 10.0]
    low = -0.999
    high = 10.0
    f_low = npv(low)
    f_high = npv(high)

    if f_low * f_high > 0:
        # Expand upper bound if needed
        for exp_high in [50.0, 100.0, 500.0]:
            if f_low * npv(exp_high) <= 0:
                high = exp_high
                break
        else:
            return None

    for _ in range(max_iter):
        mid = (low + high) / 2.0
        f_mid = npv(mid)
        if abs(f_mid) < tol or (high - low) / 2.0 < tol:
            return mid
        if f_low * f_mid <= 0:
            high = mid
        else:
            low = mid
            f_low = f_mid

    return (low + high) / 2.0


def calculate_user_return_metrics(
    user_id: int,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Computes both Time-Weighted Return (TWR) and Money-Weighted Return (XIRR) for a user's total portfolio.
    
    XIRR Rules:
    - DEPOSIT: Cash entering portfolio from investor -> Outflow for investor (-amount)
    - WITHDRAWAL: Cash leaving portfolio to investor -> Inflow for investor (+amount)
    - CURRENT TOTAL PORTFOLIO VALUE (Holdings + Cash): Final terminal cash flow today (+value)
    
    TWR Rules:
    - Sub-period geometric linking eliminating cash-flow timing bias.
    """
    conn = get_db_connection(db_path)
    cursor = conn.cursor()

    try:
        # 1. Fetch user accounts
        accounts = get_user_accounts(user_id, active_only=True, db_path=db_path)
        acc_ids = [a["id"] for a in accounts]

        if not acc_ids:
            return {
                "user_id": user_id,
                "twr_pct": 0.0,
                "xirr_pct": 0.0,
                "total_invested": 0.0,
                "current_value": 0.0,
                "cash_flows_count": 0,
                "has_valid_metrics": False,
                "message": "Belum ada akun portofolio aktif."
            }

        # 2. Fetch current overview
        summary = calculate_user_portfolio_summary(user_id, db_path=db_path)
        current_total_value = float(summary.get("total_portfolio_value", 0.0))
        total_cost_basis = float(summary.get("total_cost_basis", 0.0))
        total_cash = float(summary.get("total_cash", 0.0))
        total_pnl = float(summary.get("total_unrealized_pnl", 0.0)) + float(summary.get("total_realized_pnl", 0.0))

        # 3. Fetch external cash flows (DEPOSIT & WITHDRAWAL)
        placeholders = ",".join("?" for _ in acc_ids)
        cursor.execute(f"""
            SELECT transaction_type, amount, transaction_date, created_at
            FROM transactions
            WHERE account_id IN ({placeholders})
            AND transaction_type IN ('DEPOSIT', 'WITHDRAWAL')
            ORDER BY transaction_date ASC, created_at ASC
        """, acc_ids)
        external_txs = [dict(r) for r in cursor.fetchall()]

        # 4. Also check for earliest transactions (BUY) if no explicit deposits exist
        cursor.execute(f"""
            SELECT transaction_type, amount, transaction_date, created_at
            FROM transactions
            WHERE account_id IN ({placeholders})
            ORDER BY transaction_date ASC, created_at ASC
            LIMIT 1
        """, acc_ids)
        earliest_tx = cursor.fetchone()

    finally:
        conn.close()

    today = datetime.date.today()
    cash_flows_for_xirr: List[Tuple[datetime.date, float]] = []

    for tx in external_txs:
        raw_date = tx.get("transaction_date") or str(tx.get("created_at") or today.isoformat())[:10]
        try:
            cf_date = datetime.datetime.strptime(raw_date[:10], "%Y-%m-%d").date()
        except Exception:
            cf_date = today

        amt = float(tx.get("amount") or 0.0)
        ttype = str(tx.get("transaction_type")).upper()

        if ttype == "DEPOSIT":
            cash_flows_for_xirr.append((cf_date, -amt))
        elif ttype == "WITHDRAWAL":
            cash_flows_for_xirr.append((cf_date, amt))

    # If no explicit DEPOSIT transactions recorded, synthesize initial deposit from initial cost/capital
    if not any(cf[1] < 0 for cf in cash_flows_for_xirr):
        initial_date = today
        if earliest_tx and earliest_tx["transaction_date"]:
            try:
                initial_date = datetime.datetime.strptime(str(earliest_tx["transaction_date"])[:10], "%Y-%m-%d").date()
            except Exception:
                initial_date = today
        
        initial_invested = total_cost_basis + total_cash
        if initial_invested > 0:
            cash_flows_for_xirr.insert(0, (initial_date, -initial_invested))

    # Add terminal portfolio value today as positive cash inflow
    if current_total_value > 0:
        cash_flows_for_xirr.append((today, current_total_value))

    # Calculate XIRR
    xirr_rate = solve_xirr(cash_flows_for_xirr)
    xirr_pct = round(xirr_rate * 100.0, 2) if xirr_rate is not None else 0.0

    # Calculate TWR (Time-Weighted Return)
    # Fetch snapshots for sub-period valuation
    snapshots = get_portfolio_snapshots(user_id=user_id, account_id=None, db_path=db_path)
    
    twr_rate = 0.0
    if len(external_txs) <= 1:
        # Simple TWR when there are no intermediate cash flow additions:
        total_in = abs(sum(cf[1] for cf in cash_flows_for_xirr if cf[1] < 0))
        if total_in > 0:
            twr_rate = (current_total_value - total_in) / total_in
        else:
            twr_rate = 0.0
    else:
        # Geometric linking across sub-periods with intermediate deposits/withdrawals
        # Sub-period returns: R_k = (V_end - CF_k) / V_start
        cum_factor = 1.0
        # Build chronological event timeline
        # Start from first cash flow
        sorted_cfs = sorted([cf for cf in cash_flows_for_xirr if cf[0] < today], key=lambda x: x[0])
        if sorted_cfs:
            # We approximate sub-period values from snapshots or linear capital tracking
            prev_capital = abs(sorted_cfs[0][1])
            for i in range(1, len(sorted_cfs)):
                cf_date, cf_amount = sorted_cfs[i]
                # Find snapshot nearest to cf_date
                matching_snaps = [s for s in snapshots if str(s.get("snapshot_at") or "")[:10] <= cf_date.isoformat()]
                v_pre = float(matching_snaps[-1]["total_value"]) if matching_snaps else prev_capital
                
                sub_return = (v_pre - prev_capital) / prev_capital if prev_capital > 0 else 0.0
                cum_factor *= (1.0 + sub_return)
                prev_capital = max(1.0, v_pre + (-cf_amount if cf_amount < 0 else -cf_amount))

            # Final period from last CF to today
            if prev_capital > 0:
                final_sub = (current_total_value - prev_capital) / prev_capital
                cum_factor *= (1.0 + final_sub)
            twr_rate = cum_factor - 1.0
        else:
            total_in = abs(sum(cf[1] for cf in cash_flows_for_xirr if cf[1] < 0))
            twr_rate = (current_total_value - total_in) / total_in if total_in > 0 else 0.0

    twr_pct = round(twr_rate * 100.0, 2)

    return {
        "user_id": user_id,
        "twr_pct": twr_pct,
        "xirr_pct": xirr_pct,
        "total_invested": round(abs(sum(cf[1] for cf in cash_flows_for_xirr if cf[1] < 0)), 2),
        "current_value": round(current_total_value, 2),
        "cash_flows_count": len(cash_flows_for_xirr),
        "has_valid_metrics": True,
        "twr_description": "Time-Weighted Return: mengukur kinerja murni strategi & pemilihan aset tanpa bias waktu penambahan/penarikan modal.",
        "xirr_description": "Money-Weighted Return: mengukur laju pengembalian tahunan riil (annualized) atas kas yang Anda investasikan."
    }
