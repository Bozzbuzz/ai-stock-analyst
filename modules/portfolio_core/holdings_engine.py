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

# W-V18: asset classes without a live price feed — valuation must be updated manually.
PHYSICAL_ASSET_CLASSES = {"PROPERTY", "VEHICLE", "COMMODITY"}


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
                # W-V18: preserve manual valuation timestamp — this upsert never writes to
                # last_valued_at, so it survives recalculation untouched.
                cursor.execute(
                    "SELECT last_valued_at, custom_annual_growth_rate FROM holdings WHERE account_id = ? AND asset_id = ?",
                    (account_id, asset_id)
                )
                existing_row = cursor.fetchone()
                last_valued_at = existing_row["last_valued_at"] if existing_row else None
                custom_annual_growth_rate = existing_row["custom_annual_growth_rate"] if existing_row else None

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

                cursor.execute(
                    "SELECT id, last_valued_at, custom_annual_growth_rate FROM holdings WHERE account_id = ? AND asset_id = ?",
                    (account_id, asset_id)
                )
                h_row = cursor.fetchone()
                holding_id = h_row["id"] if h_row else None
                last_valued_at = h_row["last_valued_at"] if h_row else None
                custom_annual_growth_rate = h_row["custom_annual_growth_rate"] if h_row else None

                # Fetch liabilities for this holding
                liabilities_list = []
                total_liab_val = 0.0
                if holding_id:
                    try:
                        from modules.portfolio_core.liability_engine import get_liabilities_for_holding
                        liabilities_list = get_liabilities_for_holding(holding_id, db_path=db_path)
                        total_liab_val = sum(float(l.get("outstanding_balance", 0.0)) for l in liabilities_list)
                    except Exception as e:
                        logger.warning(f"Error fetching liabilities for holding {holding_id}: {e}")

                calculated_holdings.append({
                    "holding_id": holding_id,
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
                    "realized_pnl": realized_pnl,
                    "last_valued_at": last_valued_at,
                    "custom_annual_growth_rate": custom_annual_growth_rate,
                    "liabilities": liabilities_list,
                    "total_liabilities": round(total_liab_val, 2)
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


def mark_holding_valued(
    account_id: int,
    asset_id: int,
    db_path: Optional[str] = None
) -> Optional[str]:
    """
    Stamps a holding's last_valued_at with the current time (W-V18 manual valuation workflow
    for physical assets without a live price feed). Returns the new timestamp.
    """
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE holdings SET last_valued_at = CURRENT_TIMESTAMP WHERE account_id = ? AND asset_id = ?",
            (account_id, asset_id)
        )
        conn.commit()
        cursor.execute(
            "SELECT last_valued_at FROM holdings WHERE account_id = ? AND asset_id = ?",
            (account_id, asset_id)
        )
        row = cursor.fetchone()
        return row["last_valued_at"] if row else None
    finally:
        conn.close()


def edit_holding_position(
    account_id: int,
    asset_id: int,
    new_quantity: float,
    new_average_cost: float,
    db_path: Optional[str] = None,
    notes: Optional[str] = None
) -> Dict[str, Any]:
    """
    Safely adjusts quantity and average buy cost for a holding in an account.
    Updates BUY transaction(s) directly to maintain ledger consistency.

    For physical assets (PROPERTY/VEHICLE/COMMODITY — no live price feed), this doubles as
    the manual valuation workflow (W-V18): new_average_cost is the user-entered estimated
    value, and last_valued_at is stamped automatically since there is no separate "market
    price" concept for these asset classes (see holdings_engine current_value fallback).
    """
    if new_quantity <= 0 or new_average_cost <= 0:
        raise ValueError("Quantity dan Average Cost harus lebih besar dari 0.")

    txs = get_account_transactions(account_id, limit=5000, db_path=db_path)
    asset_txs = [t for t in txs if t.get("asset_id") == asset_id]

    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        buy_txs = [t for t in asset_txs if t.get("transaction_type", "").upper() == "BUY"]
        tx_notes = notes.strip() if notes and notes.strip() else 'Added via Holding Edit'

        if not buy_txs:
            cursor.execute(
                """
                INSERT INTO transactions (account_id, asset_id, transaction_type, quantity, price, amount, transaction_date, notes)
                VALUES (?, ?, 'BUY', ?, ?, ?, CURRENT_TIMESTAMP, ?)
                """,
                (account_id, asset_id, float(new_quantity), float(new_average_cost), float(new_quantity * new_average_cost), tx_notes)
            )
        elif len(buy_txs) == 1:
            tx_id = buy_txs[0]["id"]
            if notes and notes.strip():
                cursor.execute(
                    """
                    UPDATE transactions
                    SET quantity = ?, price = ?, amount = ?, notes = ?
                    WHERE id = ?
                    """,
                    (float(new_quantity), float(new_average_cost), float(new_quantity * new_average_cost), notes.strip(), tx_id)
                )
            else:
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
            if notes and notes.strip():
                cursor.execute(
                    """
                    UPDATE transactions
                    SET quantity = ?, price = ?, amount = ?, notes = ?
                    WHERE id = ?
                    """,
                    (float(new_quantity), float(new_average_cost), float(new_quantity * new_average_cost), notes.strip(), first_tx_id)
                )
            else:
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

    if target_holding and (target_holding.get("asset_class") or "").upper() in PHYSICAL_ASSET_CLASSES:
        target_holding["last_valued_at"] = mark_holding_valued(account_id, asset_id, db_path=db_path)

    return {"success": True, "holding": target_holding}

