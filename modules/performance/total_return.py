"""
Total Return Calculation Engine (Task W10.5-4)
Formula: Total Return = Capital Gain + Dividend + Interest + Coupon - Fees - Tax
Computes metrics per-account and aggregated per-user.
File: modules/performance/total_return.py
"""

import logging
from typing import Dict, Any, Optional, List
from database.db import get_db_connection
from modules.portfolio_core.account import get_account_by_id, get_user_accounts
from modules.portfolio_core.holdings_engine import get_account_holdings
from modules.portfolio_core.pnl_engine import calculate_account_pnl

logger = logging.getLogger("modules.performance.total_return")


def calculate_account_total_return(
    account_id: int,
    cost_method: str = "AVERAGE",
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Calculates total return for a single account.
    Total Return = Capital Gain (Realized + Unrealized) + Dividend + Interest + Coupon - Fees - Tax.
    """
    account = get_account_by_id(account_id, db_path=db_path)
    if not account:
        raise ValueError(f"Account {account_id} not found")

    # 1. P&L from holdings
    pnl_data = calculate_account_pnl(account_id, cost_method=cost_method, db_path=db_path)
    unrealized_pnl = float(pnl_data["total_unrealized_pnl"])
    realized_pnl = float(pnl_data["total_realized_pnl"])
    capital_gain = unrealized_pnl + realized_pnl

    # 2. Fetch all transaction records for this account
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM transactions WHERE account_id = ?", (account_id,))
        txs = [dict(r) for r in cursor.fetchall()]
    finally:
        conn.close()

    total_dividend = 0.0
    total_interest = 0.0
    total_coupon = 0.0
    standalone_fees = 0.0
    standalone_tax = 0.0
    total_trading_fees = 0.0
    total_deposit = 0.0
    total_withdrawal = 0.0

    for tx in txs:
        ttype = str(tx.get("transaction_type", "")).upper()
        amt = float(tx.get("amount", 0.0))
        fee = float(tx.get("fee", 0.0))
        tax = float(tx.get("tax", 0.0))

        total_trading_fees += fee

        if ttype == "DIVIDEND":
            total_dividend += amt
            standalone_tax += tax
        elif ttype == "INTEREST":
            total_interest += amt
            standalone_tax += tax
        elif ttype == "COUPON":
            total_coupon += amt
            standalone_tax += tax
        elif ttype == "FEE":
            standalone_fees += amt
        elif ttype == "TAX":
            standalone_tax += amt
        elif ttype == "DEPOSIT":
            total_deposit += amt
        elif ttype == "WITHDRAWAL":
            total_withdrawal += amt

    # Invested capital: Net deposits, or total cost basis + cash if deposits aren't explicitly logged
    net_deposits = total_deposit - total_withdrawal
    invested_capital = net_deposits if net_deposits > 0 else (float(pnl_data["total_cost_basis"]) + float(pnl_data["cash_balance"]))

    # Total Return Formula: Capital Gain + Dividend + Interest + Coupon - Standalone Fees - Tax
    total_return = capital_gain + total_dividend + total_interest + total_coupon - standalone_fees - standalone_tax
    total_return_pct = round((total_return / invested_capital) * 100, 2) if invested_capital > 0 else 0.0

    return {
        "account_id": account_id,
        "account_name": account["institution_name"],
        "invested_capital": round(invested_capital, 2),
        "capital_gain": round(capital_gain, 2),
        "unrealized_pnl": round(unrealized_pnl, 2),
        "realized_pnl": round(realized_pnl, 2),
        "dividend": round(total_dividend, 2),
        "interest": round(total_interest, 2),
        "coupon": round(total_coupon, 2),
        "fees": round(standalone_fees + total_trading_fees, 2),
        "tax": round(standalone_tax, 2),
        "total_return": round(total_return, 2),
        "total_return_pct": total_return_pct
    }


def calculate_user_total_return(
    user_id: int,
    cost_method: str = "AVERAGE",
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Calculates aggregated total return across all accounts owned by a user.
    """
    accounts = get_user_accounts(user_id, active_only=True, db_path=db_path)
    
    total_invested_capital = 0.0
    total_capital_gain = 0.0
    total_unrealized_pnl = 0.0
    total_realized_pnl = 0.0
    total_dividend = 0.0
    total_interest = 0.0
    total_coupon = 0.0
    total_fees = 0.0
    total_tax = 0.0
    total_return_sum = 0.0

    account_returns = []
    for acc in accounts:
        acc_ret = calculate_account_total_return(acc["id"], cost_method=cost_method, db_path=db_path)
        account_returns.append(acc_ret)

        total_invested_capital += acc_ret["invested_capital"]
        total_capital_gain += acc_ret["capital_gain"]
        total_unrealized_pnl += acc_ret["unrealized_pnl"]
        total_realized_pnl += acc_ret["realized_pnl"]
        total_dividend += acc_ret["dividend"]
        total_interest += acc_ret["interest"]
        total_coupon += acc_ret["coupon"]
        total_fees += acc_ret["fees"]
        total_tax += acc_ret["tax"]
        total_return_sum += acc_ret["total_return"]

    total_return_pct = round((total_return_sum / total_invested_capital) * 100, 2) if total_invested_capital > 0 else 0.0

    return {
        "user_id": user_id,
        "invested_capital": round(total_invested_capital, 2),
        "capital_gain": round(total_capital_gain, 2),
        "unrealized_pnl": round(total_unrealized_pnl, 2),
        "realized_pnl": round(total_realized_pnl, 2),
        "dividend": round(total_dividend, 2),
        "interest": round(total_interest, 2),
        "coupon": round(total_coupon, 2),
        "fees": round(total_fees, 2),
        "tax": round(total_tax, 2),
        "total_return": round(total_return_sum, 2),
        "total_return_pct": total_return_pct,
        "accounts": account_returns
    }


def calculate_total_return(
    account_id: Optional[int] = None,
    user_id: Optional[int] = None,
    cost_method: str = "AVERAGE",
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """Unified entrypoint for calculating total return by account_id or user_id."""
    if account_id:
        return calculate_account_total_return(account_id, cost_method=cost_method, db_path=db_path)
    elif user_id:
        return calculate_user_total_return(user_id, cost_method=cost_method, db_path=db_path)
    else:
        raise ValueError("Either account_id or user_id must be provided")
