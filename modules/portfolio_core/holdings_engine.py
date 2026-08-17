"""
Holdings Engine (Task W10-5)
Derives active asset holdings, quantities, cost basis, and P&L from transaction logs.
File: modules/portfolio_core/holdings_engine.py
"""

import logging
from typing import List, Dict, Any, Optional
from database.db import get_db_connection
from modules.transactions.models import get_account_transactions
from modules.portfolio_core.asset import get_latest_asset_price, get_asset_by_id
from modules.portfolio_core.cost_basis import calculate_cost_basis_fifo, calculate_cost_basis_average

logger = logging.getLogger("modules.portfolio_core.holdings_engine")


def update_account_holdings(
    account_id: int,
    cost_method: str = "AVERAGE",
    db_path: Optional[str] = None
) -> List[Dict[str, Any]]:
    txs = get_account_transactions(account_id, limit=5000, db_path=db_path)
    
    txs_by_asset: Dict[int, List[Dict[str, Any]]] = {}
    for tx in txs:
        asset_id = tx.get("asset_id")
        if asset_id:
            if asset_id not in txs_by_asset:
                txs_by_asset[asset_id] = []
            txs_by_asset[asset_id].append(tx)

    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    calculated_holdings = []

    try:
        for asset_id, asset_txs in txs_by_asset.items():
            if cost_method.upper() == "FIFO":
                qty, cost_basis, realized_pnl = calculate_cost_basis_fifo(asset_txs)
            else:
                qty, cost_basis, realized_pnl = calculate_cost_basis_average(asset_txs)

            asset_info = get_asset_by_id(asset_id, db_path=db_path)
            latest_price = get_latest_asset_price(asset_id, db_path=db_path)
            
            if latest_price == 0.0 and asset_txs:
                for t in reversed(asset_txs):
                    p = float(t.get("price", 0.0))
                    if p > 0:
                        latest_price = p
                        break

            avg_unit_cost = cost_basis / qty if qty > 0 else 0.0
            current_val = round(qty * latest_price, 2)
            unrealized_pnl = round(current_val - cost_basis, 2) if qty > 0 else 0.0

            if qty > 0 or realized_pnl != 0.0:
                cursor.execute(
                    """
                    INSERT INTO holdings (
                        account_id, asset_id, quantity, average_cost,
                        current_value, unrealized_pnl, realized_pnl, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                    ON CONFLICT(account_id, asset_id) DO UPDATE SET
                        quantity = excluded.quantity,
                        average_cost = excluded.average_cost,
                        current_value = excluded.current_value,
                        unrealized_pnl = excluded.unrealized_pnl,
                        realized_pnl = excluded.realized_pnl,
                        updated_at = CURRENT_TIMESTAMP
                    """,
                    (account_id, asset_id, qty, avg_unit_cost, current_val, unrealized_pnl, realized_pnl)
                )
                
                calculated_holdings.append({
                    "account_id": account_id,
                    "asset_id": asset_id,
                    "symbol": asset_info["symbol"] if asset_info else f"ASSET_{asset_id}",
                    "name": asset_info["name"] if asset_info else "",
                    "asset_class": asset_info["asset_class"] if asset_info else "EQUITY",
                    "quantity": qty,
                    "average_cost": avg_unit_cost,
                    "total_cost_basis": cost_basis,
                    "current_price": latest_price,
                    "current_value": current_val,
                    "unrealized_pnl": unrealized_pnl,
                    "unrealized_pnl_pct": round((unrealized_pnl / cost_basis) * 100, 2) if cost_basis > 0 else 0.0,
                    "realized_pnl": realized_pnl
                })
            else:
                cursor.execute("DELETE FROM holdings WHERE account_id = ? AND asset_id = ?", (account_id, asset_id))

        conn.commit()
        return calculated_holdings
    except Exception as e:
        conn.rollback()
        logger.error(f"Error updating holdings for account {account_id}: {e}")
        raise e
    finally:
        conn.close()


def get_account_holdings(
    account_id: int,
    cost_method: str = "AVERAGE",
    db_path: Optional[str] = None
) -> List[Dict[str, Any]]:
    return update_account_holdings(account_id, cost_method=cost_method, db_path=db_path)


def edit_holding_position(
    account_id: int,
    asset_id: int,
    new_quantity: float,
    new_average_cost: float,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Safely adjusts quantity and average buy cost for a holding in an account.
    Updates BUY transaction(s) directly to maintain ledger consistency.
    """
    if new_quantity <= 0 or new_average_cost <= 0:
        raise ValueError("Quantity dan Average Cost harus lebih besar dari 0.")

    txs = get_account_transactions(account_id, limit=5000, db_path=db_path)
    asset_txs = [t for t in txs if t.get("asset_id") == asset_id]

    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        buy_txs = [t for t in asset_txs if t.get("transaction_type", "").upper() == "BUY"]
        
        if not buy_txs:
            cursor.execute(
                """
                INSERT INTO transactions (account_id, asset_id, transaction_type, quantity, price, amount, transaction_date, notes)
                VALUES (?, ?, 'BUY', ?, ?, ?, CURRENT_TIMESTAMP, 'Added via Holding Edit')
                """,
                (account_id, asset_id, float(new_quantity), float(new_average_cost), float(new_quantity * new_average_cost))
            )
        elif len(buy_txs) == 1:
            tx_id = buy_txs[0]["id"]
            cursor.execute(
                """
                UPDATE transactions
                SET quantity = ?, price = ?, amount = ?
                WHERE id = ?
                """,
                (float(new_quantity), float(new_average_cost), float(new_quantity * new_average_cost), tx_id)
            )
        else:
            first_tx_id = buy_txs[0]["id"]
            other_buy_ids = [t["id"] for t in buy_txs[1:]]
            placeholders = ",".join(["?"] * len(other_buy_ids))
            cursor.execute(f"DELETE FROM transactions WHERE id IN ({placeholders})", other_buy_ids)
            cursor.execute(
                """
                UPDATE transactions
                SET quantity = ?, price = ?, amount = ?
                WHERE id = ?
                """,
                (float(new_quantity), float(new_average_cost), float(new_quantity * new_average_cost), first_tx_id)
            )

        conn.commit()
    except Exception as e:
        conn.rollback()
        logger.error(f"Error editing holding position for account {account_id}, asset {asset_id}: {e}")
        raise e
    finally:
        conn.close()

    updated = update_account_holdings(account_id, db_path=db_path)
    target_holding = next((h for h in updated if h["asset_id"] == asset_id), None)
    return {"success": True, "holding": target_holding}

