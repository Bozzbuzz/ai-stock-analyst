"""
Future Value Projection Engine (Task W-V20)
Fase 3b dari Epic "Net Worth Intelligence".
Calculates compound growth projections for physical asset holdings (PROPERTY, VEHICLE, COMMODITY)
and projects aggregate user Net Worth into the future.
File: modules/portfolio_core/future_value_engine.py
"""

import logging
from typing import List, Dict, Any, Optional
from database.db import get_db_connection
from modules.portfolio_core.account import get_user_accounts, get_cash_balance
from modules.portfolio_core.holdings_engine import get_account_holdings, PHYSICAL_ASSET_CLASSES
from modules.portfolio_core.liability_engine import get_total_liabilities_for_user

logger = logging.getLogger("modules.portfolio_core.future_value_engine")

# Generic default annual growth/depreciation rates per asset class (rule of thumb)
DEFAULT_GROWTH_RATES: Dict[str, float] = {
    "PROPERTY": 0.05,     # +5.0% / year (estimated property appreciation in Indonesia)
    "VEHICLE": -0.12,     # -12.0% / year (estimated vehicle depreciation)
    "COMMODITY": 0.06,    # +6.0% / year (estimated long-term gold/precious metals appreciation)
}

PROJECTION_DISCLAIMER = (
    "Proyeksi ini estimasi kasar berbasis asumsi rate tetap, BUKAN prediksi finansial akurat. "
    "Nilai aktual bisa sangat berbeda tergantung kondisi pasar."
)


def get_default_growth_rate(asset_class: str) -> float:
    """
    Returns default annual growth/depreciation rate for an asset class.
    Only physical asset classes (PROPERTY, VEHICLE, COMMODITY) have non-zero default rates.
    """
    if not asset_class:
        return 0.0
    return DEFAULT_GROWTH_RATES.get(asset_class.upper(), 0.0)


def calculate_projected_value(current_value: float, annual_rate: float, years: int) -> float:
    """
    Computes compound growth projection: projected_value = current_value * (1 + annual_rate) ** years.
    Returns value rounded to 2 decimal places.
    """
    if current_value <= 0 or years <= 0:
        return round(float(current_value), 2)
    
    rate = float(annual_rate)
    projected = float(current_value) * ((1.0 + rate) ** int(years))
    return round(projected, 2)


def set_custom_growth_rate(
    holding_id: int,
    rate: Optional[float],
    db_path: Optional[str] = None
) -> bool:
    """
    Sets or clears custom_annual_growth_rate for a specific holding (overriding default category rate).
    Pass rate=None to clear override and return to category default.
    """
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        if rate is not None:
            formatted_rate = float(rate)
            cursor.execute(
                "UPDATE holdings SET custom_annual_growth_rate = ? WHERE id = ?",
                (formatted_rate, holding_id)
            )
        else:
            cursor.execute(
                "UPDATE holdings SET custom_annual_growth_rate = NULL WHERE id = ?",
                (holding_id,)
            )
        conn.commit()
        return cursor.rowcount > 0
    except Exception as e:
        conn.rollback()
        logger.error(f"Error setting custom growth rate for holding {holding_id}: {e}")
        raise e
    finally:
        conn.close()


def get_holding_projection(
    holding_id: int,
    years_list: Optional[List[int]] = None,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Returns future value projections for a single holding across specified year horizons.
    """
    if years_list is None:
        years_list = [1, 5, 10, 20]

    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT 
                h.id as holding_id,
                h.account_id,
                h.asset_id,
                h.current_value,
                h.custom_annual_growth_rate,
                a.symbol,
                a.name,
                a.asset_class
            FROM holdings h
            JOIN assets a ON h.asset_id = a.id
            WHERE h.id = ?
            """,
            (holding_id,)
        )
        row = cursor.fetchone()
        if not row:
            return {"status": "ERROR", "error": f"Holding ID {holding_id} not found."}

        cur_val = float(row["current_value"] or 0.0)
        acls = (row["asset_class"] or "").upper()
        custom_rate = row["custom_annual_growth_rate"]
        custom_rate_val = float(custom_rate) if custom_rate is not None else None
        default_rate = get_default_growth_rate(acls)

        is_physical = acls in PHYSICAL_ASSET_CLASSES
        if is_physical:
            active_rate = custom_rate_val if custom_rate_val is not None else default_rate
            is_projected = True
        else:
            active_rate = 0.0
            is_projected = False

        projections = {
            y: calculate_projected_value(cur_val, active_rate, y) if is_projected else cur_val
            for y in years_list
        }

        return {
            "status": "SUCCESS",
            "holding_id": holding_id,
            "symbol": row["symbol"],
            "name": row["name"],
            "asset_class": acls,
            "current_value": cur_val,
            "default_growth_rate": default_rate,
            "custom_growth_rate": custom_rate_val,
            "active_growth_rate": active_rate,
            "is_custom": custom_rate_val is not None,
            "is_projected": is_projected,
            "projections": projections,
            "disclaimer": PROJECTION_DISCLAIMER
        }
    finally:
        conn.close()


def get_portfolio_net_worth_projection(
    user_id: int,
    years: int = 10,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Computes aggregate portfolio projected Net Worth for a given year horizon.
    - Physical assets (PROPERTY, VEHICLE, COMMODITY) are projected using active growth rate.
    - Non-physical assets (EQUITY, CRYPTO, FOREX, DEPOSIT) are carried at current_value.
    - Cash balances are carried at current balance.
    - Liabilities are carried at current outstanding_balance (constant).
    """
    accounts = get_user_accounts(user_id, active_only=True, db_path=db_path)
    total_cash = 0.0
    all_holdings: List[Dict[str, Any]] = []

    for acc in accounts:
        acc_id = acc["id"]
        total_cash += get_cash_balance(acc_id, db_path=db_path)
        h_list = get_account_holdings(acc_id, db_path=db_path)
        all_holdings.extend(h_list)

    total_liabilities = get_total_liabilities_for_user(user_id, db_path=db_path)

    current_holdings_val = 0.0
    projected_holdings_val = 0.0

    for h in all_holdings:
        acls = (h.get("asset_class") or "").upper()
        cur_val = float(h.get("current_value", 0.0))
        current_holdings_val += cur_val

        custom_rate = h.get("custom_annual_growth_rate")
        if acls in PHYSICAL_ASSET_CLASSES:
            rate = float(custom_rate) if custom_rate is not None else get_default_growth_rate(acls)
            proj_val = calculate_projected_value(cur_val, rate, years)
        else:
            proj_val = cur_val

        projected_holdings_val += proj_val

    current_total_assets = current_holdings_val + total_cash
    projected_total_assets = projected_holdings_val + total_cash

    current_net_worth = current_total_assets - total_liabilities
    projected_net_worth = projected_total_assets - total_liabilities
    net_worth_change = projected_net_worth - current_net_worth

    return {
        "status": "SUCCESS",
        "user_id": user_id,
        "years": years,
        "current_total_assets": round(current_total_assets, 2),
        "projected_total_assets": round(projected_total_assets, 2),
        "total_liabilities": round(total_liabilities, 2),
        "current_net_worth": round(current_net_worth, 2),
        "projected_net_worth": round(projected_net_worth, 2),
        "net_worth_change": round(net_worth_change, 2),
        "disclaimer": PROJECTION_DISCLAIMER
    }
