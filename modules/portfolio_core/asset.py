"""
Asset Model & Asset Price Model (Task W10-3)
Generic instrument representation and historical asset price manager.
File: modules/portfolio_core/asset.py
"""

import logging
from typing import Optional, Dict, Any, List
from database.db import get_db_connection
from database.models import AssetClass

logger = logging.getLogger("modules.portfolio_core.asset")


def get_or_create_asset(
    symbol: str,
    asset_class: str = "EQUITY",
    name: Optional[str] = None,
    currency: str = "IDR",
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    clean_symbol = symbol.upper().strip()
    valid_classes = [ac.value for ac in AssetClass]
    norm_class = asset_class.upper().strip()
    if norm_class not in valid_classes:
        norm_class = AssetClass.EQUITY.value

    clean_name = name.strip() if name else clean_symbol

    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM assets WHERE symbol = ?", (clean_symbol,))
        row = cursor.fetchone()
        if row:
            return dict(row)

        cursor.execute(
            """
            INSERT INTO assets (symbol, asset_class, name, currency)
            VALUES (?, ?, ?, ?)
            """,
            (clean_symbol, norm_class, clean_name, currency.upper())
        )
        asset_id = cursor.lastrowid
        conn.commit()

        cursor.execute("SELECT * FROM assets WHERE id = ?", (asset_id,))
        return dict(cursor.fetchone())
    except Exception as e:
        conn.rollback()
        logger.error(f"Error getting/creating asset {clean_symbol}: {e}")
        raise e
    finally:
        conn.close()


def get_asset_by_id(asset_id: int, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM assets WHERE id = ?", (asset_id,))
        row = cursor.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def update_asset_price(
    asset_id: int,
    price: float,
    source: str = "yfinance",
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO asset_prices (asset_id, price, source)
            VALUES (?, ?, ?)
            """,
            (asset_id, float(price), source)
        )
        conn.commit()
        return {"asset_id": asset_id, "price": float(price), "source": source}
    except Exception as e:
        conn.rollback()
        logger.error(f"Error updating price for asset_id {asset_id}: {e}")
        raise e
    finally:
        conn.close()


def get_latest_asset_price(asset_id: int, db_path: Optional[str] = None) -> float:
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT price FROM asset_prices WHERE asset_id = ? ORDER BY timestamp DESC, id DESC LIMIT 1",
            (asset_id,)
        )
        row = cursor.fetchone()
        return float(row["price"]) if row else 0.0
    finally:
        conn.close()
