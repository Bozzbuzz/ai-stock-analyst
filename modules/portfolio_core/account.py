"""
Account Model (Task W10-2)
Supports multi-account per user across various financial institution types.
File: modules/portfolio_core/account.py
"""

import logging
from typing import List, Optional, Dict, Any
from database.db import get_db_connection
from database.models import AccountType

logger = logging.getLogger("modules.portfolio_core.account")


def create_account(
    user_id: int,
    account_type: str,
    institution_name: str,
    account_number: Optional[str] = None,
    currency: str = "IDR",
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """Creates a new financial account for a given user_id."""
    valid_types = [t.value for t in AccountType]
    norm_type = account_type.upper().strip()
    if norm_type not in valid_types:
        norm_type = AccountType.EQUITY_BROKER.value

    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO accounts (user_id, account_type, institution_name, account_number, currency)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, norm_type, institution_name.strip(), account_number, currency.upper())
        )
        account_id = cursor.lastrowid
        
        cursor.execute(
            """
            INSERT INTO cash_balances (account_id, balance, currency)
            VALUES (?, 0.0, ?)
            ON CONFLICT(account_id) DO NOTHING
            """,
            (account_id, currency.upper())
        )
        
        conn.commit()
        return get_account_by_id(account_id, db_path=db_path)
    except Exception as e:
        conn.rollback()
        logger.error(f"Error creating account for user {user_id}: {e}")
        raise e
    finally:
        conn.close()


def get_user_accounts(user_id: int, active_only: bool = True, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Fetches all accounts owned by a specific user_id."""
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        query = "SELECT a.*, c.balance as cash_balance FROM accounts a LEFT JOIN cash_balances c ON a.id = c.account_id WHERE a.user_id = ?"
        params = [user_id]
        if active_only:
            query += " AND a.is_active = 1"
        query += " ORDER BY a.created_at ASC"
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_account_by_id(account_id: int, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Retrieves account details by account_id."""
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT a.*, c.balance as cash_balance FROM accounts a LEFT JOIN cash_balances c ON a.id = c.account_id WHERE a.id = ?",
            (account_id,)
        )
        row = cursor.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_cash_balance(account_id: int, db_path: Optional[str] = None) -> float:
    """Retrieves cash balance for an account."""
    acc = get_account_by_id(account_id, db_path=db_path)
    return float(acc.get("cash_balance", 0.0)) if acc else 0.0


def update_cash_balance(account_id: int, new_balance: float, db_path: Optional[str] = None) -> bool:
    """Updates the cash balance for an account."""
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO cash_balances (account_id, balance, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(account_id) DO UPDATE SET balance = excluded.balance, updated_at = CURRENT_TIMESTAMP
            """,
            (account_id, float(new_balance))
        )
        conn.commit()
        return True
    except Exception as e:
        conn.rollback()
        logger.error(f"Error updating cash balance for account {account_id}: {e}")
        return False
    finally:
        conn.close()


def update_account_sync(
    account_id: int,
    last_synced_at: Optional[str] = None,
    db_path: Optional[str] = None
) -> bool:
    """Updates the last_synced_at timestamp for an account."""
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            UPDATE accounts
            SET last_synced_at = COALESCE(?, CURRENT_TIMESTAMP)
            WHERE id = ?
            """,
            (last_synced_at, account_id)
        )
        conn.commit()
        return cursor.rowcount > 0
    except Exception as e:
        conn.rollback()
        logger.error(f"Error updating account sync for {account_id}: {e}")
        return False
    finally:
        conn.close()


def delete_account(account_id: int, user_id: int, db_path: Optional[str] = None) -> bool:
    """Deactivates/deletes an account owned by user_id."""
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            "DELETE FROM accounts WHERE id = ? AND user_id = ?",
            (account_id, user_id)
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()
