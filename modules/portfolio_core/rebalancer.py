"""
Target Allocation & Rebalancing Simulator Engine (Task W13.1-2)
File: modules/portfolio_core/rebalancer.py
"""

import logging
from typing import Dict, Any, List, Optional
from database.db import get_db_connection
from modules.portfolio_core.pnl_engine import calculate_user_portfolio_summary

logger = logging.getLogger("modules.portfolio_core.rebalancer")

DEFAULT_TARGET_ALLOCATION = {
    "equity_pct": 40.0,
    "forex_pct": 15.0,
    "crypto_pct": 5.0,
    "deposit_pct": 25.0,
    "cash_pct": 15.0
}


def get_user_target_allocation(user_id: int, db_path: Optional[str] = None) -> Dict[str, float]:
    """Fetches user target asset allocation percentages or returns standard default."""
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT equity_pct, forex_pct, crypto_pct, deposit_pct, cash_pct
            FROM target_allocations
            WHERE user_id = ?
            """,
            (user_id,)
        )
        row = cursor.fetchone()
        if row:
            return {
                "equity_pct": float(row["equity_pct"]),
                "forex_pct": float(row["forex_pct"]),
                "crypto_pct": float(row["crypto_pct"]),
                "deposit_pct": float(row["deposit_pct"]),
                "cash_pct": float(row["cash_pct"])
            }
        return DEFAULT_TARGET_ALLOCATION.copy()
    finally:
        conn.close()


def set_user_target_allocation(
    user_id: int,
    equity_pct: float,
    forex_pct: float,
    crypto_pct: float,
    deposit_pct: float,
    cash_pct: float,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """Validates and saves user target allocation percentages. Total must equal ~100%."""
    total = equity_pct + forex_pct + crypto_pct + deposit_pct + cash_pct
    if abs(total - 100.0) > 0.5:
        raise ValueError(f"Total alokasi target harus 100% (saat ini total = {total:.1f}%).")

    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO target_allocations (user_id, equity_pct, forex_pct, crypto_pct, deposit_pct, cash_pct, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id) DO UPDATE SET
                equity_pct = excluded.equity_pct,
                forex_pct = excluded.forex_pct,
                crypto_pct = excluded.crypto_pct,
                deposit_pct = excluded.deposit_pct,
                cash_pct = excluded.cash_pct,
                updated_at = CURRENT_TIMESTAMP
            """,
            (user_id, equity_pct, forex_pct, crypto_pct, deposit_pct, cash_pct)
        )
        conn.commit()
        return get_user_target_allocation(user_id, db_path=db_path)
    except Exception as e:
        conn.rollback()
        logger.error(f"Error saving target allocation for user {user_id}: {e}")
        raise e
    finally:
        conn.close()


def calculate_rebalancing_simulation(
    user_id: int,
    cost_method: str = "AVERAGE",
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Simulates portfolio rebalancing steps based on current actual vs target allocation.
    Returns drift calculations and recommended simulated rebalancing transactions.
    """
    target = get_user_target_allocation(user_id, db_path=db_path)
    summary = calculate_user_portfolio_summary(user_id, cost_method=cost_method, db_path=db_path)

    total_portfolio_value = float(summary.get("total_portfolio_value", 0.0))
    total_cash = float(summary.get("total_cash", 0.0))
    holdings = summary.get("all_holdings", [])

    # Calculate actual values per asset class
    actual_values = {
        "EQUITY": 0.0,
        "FOREX": 0.0,
        "CRYPTO": 0.0,
        "DEPOSIT": 0.0,
        "CASH": total_cash
    }

    for h in holdings:
        a_class = str(h.get("asset_class", "EQUITY")).upper()
        c_val = float(h.get("current_value", 0.0))
        if a_class in actual_values:
            actual_values[a_class] += c_val
        else:
            actual_values["EQUITY"] += c_val

    category_mapping = [
        ("EQUITY", "Saham (Equity)", target["equity_pct"]),
        ("FOREX", "Valas (USD)", target["forex_pct"]),
        ("CRYPTO", "Kripto (Crypto)", target["crypto_pct"]),
        ("DEPOSIT", "Sukuk & Deposito", target["deposit_pct"]),
        ("CASH", "Kas RDN / Tunai", target["cash_pct"])
    ]

    breakdown = []
    actions = []
    total_drift_abs = 0.0

    for code, label, target_pct in category_mapping:
        act_val = actual_values[code]
        act_pct = round((act_val / total_portfolio_value) * 100.0, 2) if total_portfolio_value > 0 else 0.0
        tgt_val = round((target_pct / 100.0) * total_portfolio_value, 2)
        
        drift_pct = round(act_pct - target_pct, 2)
        drift_val = round(act_val - tgt_val, 2)
        total_drift_abs += abs(drift_val)

        status = "ON_TARGET"
        if drift_val > 10000.0:
            status = "OVERWEIGHT"
            actions.append({
                "category": code,
                "label": label,
                "action": "SELL_REDUCE",
                "amount": drift_val,
                "message": f"Kurangi alokasi {label} sebesar Rp {Math_round_format(drift_val)} ({drift_pct:+.1f}%)"
            })
        elif drift_val < -10000.0:
            status = "UNDERWEIGHT"
            actions.append({
                "category": code,
                "label": label,
                "action": "BUY_ALLOCATE",
                "amount": abs(drift_val),
                "message": f"Tambah alokasi {label} sebesar Rp {Math_round_format(abs(drift_val))} ({drift_pct:+.1f}%)"
            })

        breakdown.append({
            "category": code,
            "label": label,
            "actual_value": round(act_val, 2),
            "actual_pct": act_pct,
            "target_pct": target_pct,
            "target_value": tgt_val,
            "drift_pct": drift_pct,
            "drift_value": drift_val,
            "status": status
        })

    is_balanced = len(actions) == 0

    return {
        "user_id": user_id,
        "total_portfolio_value": round(total_portfolio_value, 2),
        "total_drift_abs": round(total_drift_abs / 2.0, 2),
        "is_balanced": is_balanced,
        "breakdown": breakdown,
        "recommended_actions": actions,
        "disclaimer": "Simulasi rebalancing ini bersifat indikatif dan tidak mengeksekusi transaksi secara otomatis. Silakan lakukan eksekusi manual via alur beli/jual."
    }


def Math_round_format(val: float) -> str:
    return f"{round(val):,}".replace(",", ".")
