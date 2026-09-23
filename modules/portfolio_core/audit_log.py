"""
Audit Logging Helper Module (W-V29)

Provides robust audit trail logging for portfolio mutations:
- User ID, timestamp, action type, entity type, entity ID
- Field-level changes (old/new values) in JSON format
- Source tracking (API endpoint vs UI component)
- Client IP & User-Agent for accountability

Thread-safe and idempotent. Logging failures are caught and logged but do not
propagate to disrupt application flow (fail-open pattern for availability).
"""

import sqlite3
import json
import logging
from datetime import datetime
from typing import Optional, Dict, Any

from database.db import get_db_connection

logger = logging.getLogger("portfolio_core.audit_log")


def log_audit_event(
    user_id: int,
    action_type: str,
    entity_type: str,
    entity_id: Optional[int] = None,
    field_changes: Optional[Dict[str, Any]] = None,
    source: str = "API",
    request=None,
    db_path: Optional[str] = None
) -> bool:
    """
    Log an audit trail event for portfolio mutations.

    Args:
        user_id (int): User ID performing the action
        action_type (str): Type of action (BUY, SELL, EDIT_VALUATION, ADD_LIABILITY, etc.)
        entity_type (str): Type of entity affected (holding, liability, account, portfolio_settings)
        entity_id (int, optional): ID of affected entity (holding_id, liability_id, etc.)
        field_changes (dict, optional): Dictionary of field changes: {"field_name": {"old": val, "new": val}}
        source (str): Source of action (API endpoint path or UI component description)
        request (Flask request, optional): Flask request object to extract IP & User-Agent

    Returns:
        bool: True if logging succeeded, False if logging failed (but error is not propagated)

    Example:
        >>> log_audit_event(
        ...     user_id=123,
        ...     action_type="BUY",
        ...     entity_type="holding",
        ...     entity_id=456,
        ...     field_changes={"quantity": {"old": 100, "new": 150}, "price": {"old": 5000, "new": 5100}},
        ...     source="/api/portfolio/v10/transactions/add",
        ...     request=request
        ... )
    """
    try:
        # Extract IP & User-Agent from Flask request if provided
        ip_address = None
        user_agent = None

        if request is not None:
            try:
                ip_address = request.remote_addr or request.environ.get('REMOTE_ADDR')
                user_agent = request.headers.get('User-Agent')
            except Exception as e:
                logger.debug(f"Could not extract IP/User-Agent from request: {e}")

        # Convert field_changes to JSON string
        field_changes_json = None
        if field_changes:
            try:
                field_changes_json = json.dumps(field_changes, ensure_ascii=False)
            except Exception as e:
                logger.warning(f"Could not serialize field_changes to JSON: {e}")
                field_changes_json = json.dumps({"_error": str(e)})

        # Insert audit log entry
        conn = get_db_connection(db_path)
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO audit_log
            (user_id, timestamp, action_type, entity_type, entity_id, field_changes, source, ip_address, user_agent)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            datetime.now().isoformat(),
            action_type,
            entity_type,
            entity_id,
            field_changes_json,
            source,
            ip_address,
            user_agent
        ))

        conn.commit()
        conn.close()

        logger.debug(f"Audit log: {action_type} on {entity_type}#{entity_id} by user {user_id}")
        return True

    except Exception as e:
        logger.error(f"Failed to log audit event: {type(e).__name__}: {e}")
        return False


def get_user_audit_log(user_id: int, limit: int = 10, offset: int = 0, db_path: Optional[str] = None) -> list:
    """
    Retrieve user's audit log entries (user can only see their own).

    Args:
        user_id (int): User ID
        limit (int): Maximum entries to return (default 10)
        offset (int): Offset for pagination (default 0)
        db_path (str, optional): Custom database path

    Returns:
        list: List of audit log entries (most recent first)

    Example:
        >>> entries = get_user_audit_log(user_id=123, limit=10, offset=0)
        >>> for entry in entries:
        ...     print(f"{entry['timestamp']}: {entry['action_type']} on {entry['entity_type']}")
    """
    try:
        conn = get_db_connection(db_path)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                id, user_id, timestamp, action_type, entity_type, entity_id,
                field_changes, source, ip_address, user_agent
            FROM audit_log
            WHERE user_id = ?
            ORDER BY timestamp DESC
            LIMIT ? OFFSET ?
        """, (user_id, limit, offset))

        rows = cursor.fetchall()
        conn.close()

        results = []
        for row in rows:
            entry = {
                "id": row["id"],
                "user_id": row["user_id"],
                "timestamp": row["timestamp"],
                "action_type": row["action_type"],
                "entity_type": row["entity_type"],
                "entity_id": row["entity_id"],
                "field_changes": None,
                "source": row["source"],
                "ip_address": row["ip_address"],
                "user_agent": row["user_agent"]
            }

            # Parse field_changes JSON
            if row["field_changes"]:
                try:
                    entry["field_changes"] = json.loads(row["field_changes"])
                except Exception as e:
                    logger.warning(f"Could not parse field_changes JSON for audit log entry {row['id']}: {e}")
                    entry["field_changes"] = {}

            results.append(entry)

        return results

    except Exception as e:
        logger.error(f"Failed to retrieve audit log for user {user_id}: {type(e).__name__}: {e}")
        return []


def format_audit_log_for_display(entry: Dict[str, Any]) -> str:
    """
    Format an audit log entry into human-readable text.

    Example output: "Beli 100 lembar BBCA @ Rp 8,500 (2026-09-19 14:30 WIB)"

    Args:
        entry (dict): Audit log entry from get_user_audit_log()

    Returns:
        str: Human-readable description
    """
    action_type = entry.get("action_type", "Unknown")
    entity_type = entry.get("entity_type", "unknown")

    # Format timestamp to WIB timezone
    try:
        ts = datetime.fromisoformat(entry.get("timestamp", ""))
        time_str = ts.strftime("%d %b %Y %H:%M WIB")
    except:
        time_str = entry.get("timestamp", "Unknown time")

    # Extract field changes for readable description
    field_changes = entry.get("field_changes") or {}

    if action_type == "BUY":
        qty = field_changes.get("quantity", {}).get("new", "?")
        price = field_changes.get("price", {}).get("new", "?")
        return f"Beli {qty} lembar @ Rp {price:,.0f} ({time_str})" if isinstance(qty, (int, float)) else f"Beli ({time_str})"

    elif action_type == "SELL":
        qty = field_changes.get("quantity", {}).get("old", "?")
        price = field_changes.get("price", {}).get("new", "?")
        return f"Jual {qty} lembar @ Rp {price:,.0f} ({time_str})" if isinstance(qty, (int, float)) else f"Jual ({time_str})"

    elif action_type == "EDIT_VALUATION":
        old_val = field_changes.get("current_value", {}).get("old")
        new_val = field_changes.get("current_value", {}).get("new")
        if isinstance(old_val, (int, float)) and isinstance(new_val, (int, float)):
            return f"Ubah valuasi Rp {old_val:,.0f} → Rp {new_val:,.0f} ({time_str})"
        return f"Edit valuasi ({time_str})"

    elif action_type == "ADD_LIABILITY":
        return f"Tambah liabilitas ({time_str})"

    elif action_type == "UPDATE_LIABILITY":
        return f"Update liabilitas ({time_str})"

    elif action_type == "DELETE_LIABILITY":
        return f"Hapus liabilitas ({time_str})"

    elif action_type == "SET_GROWTH_RATE":
        rate = field_changes.get("custom_annual_growth_rate", {}).get("new", "?")
        if isinstance(rate, (int, float)):
            return f"Set growth rate {rate:.2f}% ({time_str})"
        return f"Set growth rate ({time_str})"

    elif action_type == "RESET_GROWTH_RATE":
        return f"Reset growth rate ({time_str})"

    else:
        return f"{action_type} on {entity_type} ({time_str})"
