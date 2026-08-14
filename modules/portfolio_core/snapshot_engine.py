"""
Portfolio Snapshot Engine (Task W10-8)
Records and stores periodic portfolio performance snapshots for historical tracking.
File: modules/portfolio_core/snapshot_engine.py
"""

import logging
from typing import Optional, Dict, Any, List
from database.db import get_db_connection
from modules.portfolio_core.pnl_engine import calculate_user_portfolio_summary, calculate_account_pnl

logger = logging.getLogger("modules.portfolio_core.snapshot_engine")


def create_portfolio_snapshot(
    user_id: int,
    account_id: Optional[int] = None,
    cost_method: str = "AVERAGE",
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    if account_id:
        pnl = calculate_account_pnl(account_id, cost_method=cost_method, db_path=db_path)
        total_val = pnl["total_account_value"]
        total_cash = pnl["cash_balance"]
        total_cost = pnl["total_cost_basis"]
        unrealized = pnl["total_unrealized_pnl"]
        realized = pnl["total_realized_pnl"]
    else:
        summary = calculate_user_portfolio_summary(user_id, cost_method=cost_method, db_path=db_path)
        total_val = summary["total_portfolio_value"]
        total_cash = summary["total_cash"]
        total_cost = summary["total_cost_basis"]
        unrealized = summary["total_unrealized_pnl"]
        realized = summary["total_realized_pnl"]

    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO portfolio_snapshots (
                user_id, account_id, total_value, total_cash,
                total_cost_basis, total_unrealized_pnl, total_realized_pnl
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, account_id, total_val, total_cash, total_cost, unrealized, realized)
        )
        snapshot_id = cursor.lastrowid
        conn.commit()

        cursor.execute("SELECT * FROM portfolio_snapshots WHERE id = ?", (snapshot_id,))
        return dict(cursor.fetchone())
    except Exception as e:
        conn.rollback()
        logger.error(f"Error creating portfolio snapshot for user {user_id}: {e}")
        raise e
    finally:
        conn.close()


def get_portfolio_snapshots(
    user_id: int,
    account_id: Optional[int] = None,
    limit: int = 30,
    db_path: Optional[str] = None
) -> List[Dict[str, Any]]:
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        if account_id:
            cursor.execute(
                "SELECT * FROM portfolio_snapshots WHERE user_id = ? AND account_id = ? ORDER BY snapshot_at DESC LIMIT ?",
                (user_id, account_id, limit)
            )
        else:
            cursor.execute(
                "SELECT * FROM portfolio_snapshots WHERE user_id = ? AND account_id IS NULL ORDER BY snapshot_at DESC LIMIT ?",
                (user_id, limit)
            )
        rows = cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
