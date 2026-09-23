"""
Transaction Model & Recorder (Task W10-4)
Universal transaction schema supporting 11 transaction types.
File: modules/transactions/models.py

W-V29: Integrated audit logging for all transactions.
"""

import logging
from typing import Optional, Dict, Any, List
from database.db import get_db_connection
from database.models import TransactionType
from modules.portfolio_core.audit_log import log_audit_event

logger = logging.getLogger("modules.transactions.models")


def record_transaction(
    account_id: int,
    transaction_type: str,
    asset_id: Optional[int] = None,
    quantity: float = 0.0,
    price: float = 0.0,
    amount: float = 0.0,
    fee: float = 0.0,
    tax: float = 0.0,
    currency: str = "IDR",
    transaction_date: Optional[str] = None,
    notes: Optional[str] = None,
    db_path: Optional[str] = None,
    user_id: Optional[int] = None,
    source: str = "/api/portfolio/v10/transactions/add",
    request=None
) -> Dict[str, Any]:
    """
    Records a transaction in the database.
    Supports all 11 Universal Transaction Types from C-Level directive.

    W-V29: Audit logging integrated. Logs transaction with field changes.

    Args:
        user_id (int, optional): User ID for audit logging
        source (str): Source of transaction (API endpoint or UI component)
        request (Flask request, optional): Flask request for IP/User-Agent extraction
    """
    valid_types = [tt.value for tt in TransactionType]
    norm_type = transaction_type.upper().strip()
    if norm_type not in valid_types:
        raise ValueError(f"Invalid transaction type '{transaction_type}'. Must be one of {valid_types}")

    calc_amount = amount
    if calc_amount == 0.0 and quantity > 0 and price > 0:
        calc_amount = quantity * price

    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO transactions (
                account_id, asset_id, transaction_type, quantity, price,
                amount, fee, tax, currency, transaction_date, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, COALESCE(?, CURRENT_TIMESTAMP), ?)
            """,
            (
                account_id, asset_id, norm_type, float(quantity), float(price),
                float(calc_amount), float(fee), float(tax), currency.upper(),
                transaction_date, notes
            )
        )
        tx_id = cursor.lastrowid
        conn.commit()

        result = get_transaction_by_id(tx_id, db_path=db_path)

        # W-V29: Audit logging
        if user_id is not None:
            field_changes = {
                "transaction_type": {"old": None, "new": norm_type},
                "quantity": {"old": None, "new": float(quantity)},
                "price": {"old": None, "new": float(price)},
                "amount": {"old": None, "new": float(calc_amount)},
            }
            if fee > 0:
                field_changes["fee"] = {"old": None, "new": float(fee)}
            if tax > 0:
                field_changes["tax"] = {"old": None, "new": float(tax)}

            log_audit_event(
                user_id=user_id,
                action_type=norm_type,
                entity_type="transaction",
                entity_id=tx_id,
                field_changes=field_changes,
                source=source,
                request=request,
                db_path=db_path
            )

        return result
    except Exception as e:
        conn.rollback()
        logger.error(f"Error recording transaction for account {account_id}: {e}")
        raise e
    finally:
        conn.close()


def get_transaction_by_id(tx_id: int, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Fetches transaction details by transaction ID."""
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT t.*, a.symbol as asset_symbol, a.name as asset_name
            FROM transactions t
            LEFT JOIN assets a ON t.asset_id = a.id
            WHERE t.id = ?
            """,
            (tx_id,)
        )
        row = cursor.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_account_transactions(
    account_id: int,
    limit: int = 100,
    db_path: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Retrieves all transaction logs for a specific account."""
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT t.*, a.symbol as asset_symbol, a.name as asset_name
            FROM transactions t
            LEFT JOIN assets a ON t.asset_id = a.id
            WHERE t.account_id = ?
            ORDER BY t.transaction_date ASC, t.id ASC
            LIMIT ?
            """,
            (account_id, limit)
        )
        rows = cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def delete_transaction(tx_id: int, db_path: Optional[str] = None) -> bool:
    """Deletes a transaction entry."""
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()
