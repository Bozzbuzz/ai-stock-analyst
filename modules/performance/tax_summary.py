"""
Annual Tax & Transaction Cost Breakdown Engine (Task W13.2-3)
File: modules/performance/tax_summary.py
"""

import logging
import datetime
from typing import Dict, Any, List, Optional
from database.db import get_db_connection
from modules.portfolio_core.account import get_user_accounts
from modules.transactions.models import get_account_transactions

logger = logging.getLogger("modules.performance.tax_summary")

DISCLAIMER_TEXT = (
    "Estimasi untuk keperluan informasi pribadi, BUKAN pengganti konsultasi dengan "
    "konsultan pajak profesional. Perhitungan PPh Final atas transaksi saham (0.1%) "
    "umumnya sudah dipotong otomatis oleh broker saat transaksi penjualan."
)


def get_annual_tax_cost_breakdown(
    user_id: int,
    year: Optional[int] = None,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Aggregates broker fees, tax deductions, gross realized gains/losses,
    and net realized profit for a specific calendar year.
    """
    if year is None:
        year = datetime.date.today().year

    accounts = get_user_accounts(user_id, active_only=True, db_path=db_path)
    all_txs = []
    for acc in accounts:
        txs = get_account_transactions(acc["id"], limit=10000, db_path=db_path)
        for t in txs:
            t["institution_name"] = acc.get("institution_name", "Portfolio Account")
            all_txs.append(t)

    # Filter transactions belonging to target year
    year_str = str(year)
    year_txs = []
    for t in all_txs:
        t_date = str(t.get("transaction_date") or t.get("created_at") or "")
        if t_date.startswith(year_str):
            year_txs.append(t)

    total_broker_fee = 0.0
    total_tax_paid = 0.0
    gross_realized_gain = 0.0
    gross_realized_loss = 0.0
    total_gross_trading_pnl = 0.0

    buy_volume = 0.0
    sell_volume = 0.0
    dividend_income = 0.0
    coupon_interest_income = 0.0

    for t in year_txs:
        tx_type = str(t.get("transaction_type", "")).upper()
        amount = float(t.get("amount", 0.0))
        fee = float(t.get("fee", 0.0))
        tax = float(t.get("tax", 0.0))

        total_broker_fee += fee
        total_tax_paid += tax

        if tx_type == "BUY":
            buy_volume += amount
        elif tx_type == "SELL":
            sell_volume += amount
        elif tx_type == "FEE":
            total_broker_fee += amount
        elif tx_type == "TAX":
            total_tax_paid += amount
        elif tx_type == "DIVIDEND":
            dividend_income += amount
        elif tx_type in ["INTEREST", "COUPON"]:
            coupon_interest_income += amount

    # Fetch realized PnL from accounts/snapshots
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        acc_ids = [a["id"] for a in accounts]
        if acc_ids:
            placeholders = ",".join("?" for _ in acc_ids)
            cursor.execute(
                f"SELECT SUM(realized_pnl) as total_rpnl FROM holdings WHERE account_id IN ({placeholders})",
                acc_ids
            )
            row = cursor.fetchone()
            if row and row["total_rpnl"]:
                total_gross_trading_pnl = float(row["total_rpnl"])
                if total_gross_trading_pnl >= 0:
                    gross_realized_gain = total_gross_trading_pnl
                else:
                    gross_realized_loss = abs(total_gross_trading_pnl)
    except Exception as e:
        logger.warn(f"Failed to query realized PnL for tax summary: {e}")
    finally:
        conn.close()

    net_realized_pnl = round(total_gross_trading_pnl - total_broker_fee - total_tax_paid + dividend_income + coupon_interest_income, 2)

    return {
        "user_id": user_id,
        "tax_year": year,
        "total_transactions_count": len(year_txs),
        "total_broker_fee": round(total_broker_fee, 2),
        "total_tax_paid": round(total_tax_paid, 2),
        "gross_realized_gain": round(gross_realized_gain, 2),
        "gross_realized_loss": round(gross_realized_loss, 2),
        "gross_trading_pnl": round(total_gross_trading_pnl, 2),
        "dividend_income": round(dividend_income, 2),
        "coupon_interest_income": round(coupon_interest_income, 2),
        "total_gross_income": round(total_gross_trading_pnl + dividend_income + coupon_interest_income, 2),
        "net_realized_pnl": net_realized_pnl,
        "trading_volume": {
            "buy_volume": round(buy_volume, 2),
            "sell_volume": round(sell_volume, 2),
            "total_volume": round(buy_volume + sell_volume, 2)
        },
        "disclaimer": DISCLAIMER_TEXT
    }
