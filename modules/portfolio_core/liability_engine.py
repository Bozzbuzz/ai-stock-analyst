"""
Liability Engine (Task W-V19)
Manages liabilities (KPR, vehicle loans, tax, maintenance, etc.) associated with holdings.
"""

import logging
from typing import List, Optional, Dict, Any
from database.db import get_db_connection
from database.models import LiabilityRecord, LiabilityType

logger = logging.getLogger("modules.portfolio_core.liability_engine")


def add_liability(
    holding_id: int,
    liability_type: str,
    outstanding_balance: float,
    monthly_payment: float = 0.0,
    interest_rate: Optional[float] = None,
    due_date: Optional[str] = None,
    notes: Optional[str] = None,
    db_path: Optional[str] = None,
) -> int:
    """
    Adds a new liability record linked to a holding_id.
    Returns the newly created liability_id.
    """
    # Validate liability_type against enum
    valid_types = [t.value for t in LiabilityType]
    if liability_type not in valid_types:
        raise ValueError(f"Invalid liability_type: {liability_type}. Must be one of {valid_types}")

    if outstanding_balance < 0:
        raise ValueError("outstanding_balance cannot be negative.")

    conn = get_db_connection(db_path)
    cursor = conn.cursor()

    # Verify holding exists
    cursor.execute("SELECT id FROM holdings WHERE id = ?", (holding_id,))
    if not cursor.fetchone():
        conn.close()
        raise ValueError(f"Holding with id {holding_id} does not exist.")

    cursor.execute(
        """
        INSERT INTO liabilities (
            holding_id, liability_type, outstanding_balance, monthly_payment,
            interest_rate, due_date, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            holding_id,
            liability_type,
            float(outstanding_balance),
            float(monthly_payment or 0.0),
            float(interest_rate) if interest_rate is not None else None,
            due_date,
            notes,
        ),
    )
    conn.commit()
    liability_id = cursor.lastrowid
    conn.close()

    logger.info(f"Added liability {liability_id} ({liability_type}) for holding {holding_id}")
    return liability_id


def update_liability(
    liability_id: int,
    outstanding_balance: Optional[float] = None,
    monthly_payment: Optional[float] = None,
    interest_rate: Optional[float] = None,
    due_date: Optional[str] = None,
    notes: Optional[str] = None,
    db_path: Optional[str] = None,
) -> bool:
    """
    Updates specified fields of an existing liability record.
    Partial update logic: only fields that are explicitly provided will be updated.
    """
    conn = get_db_connection(db_path)
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM liabilities WHERE id = ?", (liability_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise ValueError(f"Liability with id {liability_id} does not exist.")

    updates = []
    params = []

    if outstanding_balance is not None:
        if outstanding_balance < 0:
            conn.close()
            raise ValueError("outstanding_balance cannot be negative.")
        updates.append("outstanding_balance = ?")
        params.append(float(outstanding_balance))

    if monthly_payment is not None:
        updates.append("monthly_payment = ?")
        params.append(float(monthly_payment))

    if interest_rate is not None:
        updates.append("interest_rate = ?")
        params.append(float(interest_rate))

    if due_date is not None:
        updates.append("due_date = ?")
        params.append(due_date)

    if notes is not None:
        updates.append("notes = ?")
        params.append(notes)

    if not updates:
        conn.close()
        return False

    updates.append("updated_at = CURRENT_TIMESTAMP")
    params.append(liability_id)

    query = f"UPDATE liabilities SET {', '.join(updates)} WHERE id = ?"
    cursor.execute(query, params)
    conn.commit()
    conn.close()

    logger.info(f"Updated liability {liability_id}")
    return True


def delete_liability(liability_id: int, db_path: Optional[str] = None) -> bool:
    """
    Deletes a liability record by id.
    """
    conn = get_db_connection(db_path)
    cursor = conn.cursor()

    cursor.execute("DELETE FROM liabilities WHERE id = ?", (liability_id,))
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()

    if deleted:
        logger.info(f"Deleted liability {liability_id}")
    return deleted


def get_liability_by_id(liability_id: int, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    Fetches a single liability by id.
    """
    conn = get_db_connection(db_path)
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM liabilities WHERE id = ?", (liability_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return None
    return dict(row)


def get_liabilities_for_holding(holding_id: int, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Returns list of liability records for a specific holding.
    """
    conn = get_db_connection(db_path)
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT * FROM liabilities 
        WHERE holding_id = ? 
        ORDER BY id ASC
        """,
        (holding_id,),
    )
    rows = cursor.fetchall()
    conn.close()

    return [dict(r) for r in rows]


def get_total_liabilities_for_user(user_id: int, db_path: Optional[str] = None) -> float:
    """
    Calculates total outstanding_balance of all liabilities belonging to user's holdings.
    Join path: liabilities -> holdings -> accounts -> user_id.
    """
    conn = get_db_connection(db_path)
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT COALESCE(SUM(l.outstanding_balance), 0) AS total_liabilities
        FROM liabilities l
        JOIN holdings h ON l.holding_id = h.id
        JOIN accounts a ON h.account_id = a.id
        WHERE a.user_id = ?
        """,
        (user_id,),
    )
    row = cursor.fetchone()
    conn.close()

    return float(row["total_liabilities"]) if row else 0.0


def get_total_monthly_payments_for_user(user_id: int, db_path: Optional[str] = None) -> float:
    """
    Calculates total monthly_payment of all liabilities belonging to user's holdings.
    Join path: liabilities -> holdings -> accounts -> user_id.
    """
    conn = get_db_connection(db_path)
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT COALESCE(SUM(l.monthly_payment), 0) AS total_monthly_payment
        FROM liabilities l
        JOIN holdings h ON l.holding_id = h.id
        JOIN accounts a ON h.account_id = a.id
        WHERE a.user_id = ?
        """,
        (user_id,),
    )
    row = cursor.fetchone()
    conn.close()

    return float(row["total_monthly_payment"]) if row else 0.0
