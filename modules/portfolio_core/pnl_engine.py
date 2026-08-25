"""
Realized & Unrealized P&L Engine (Task W10-7)
Calculates current value, cost basis, unrealized P&L, realized P&L, and returns metrics.
File: modules/portfolio_core/pnl_engine.py
"""

import logging
from typing import Dict, Any, Optional, List
from database.db import get_db_connection
from modules.portfolio_core.account import get_account_by_id, get_user_accounts
from modules.portfolio_core.holdings_engine import get_account_holdings

logger = logging.getLogger("modules.portfolio_core.pnl_engine")


def calculate_account_pnl(
    account_id: int,
    cost_method: str = "AVERAGE",
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    account = get_account_by_id(account_id, db_path=db_path)
    if not account:
        raise ValueError(f"Account ID {account_id} not found")

    holdings = get_account_holdings(account_id, cost_method=cost_method, db_path=db_path)
    cash_balance = float(account.get("cash_balance") or 0.0)

    total_cost_basis = sum(float(h["total_cost_basis"]) for h in holdings)
    total_holdings_value = sum(float(h["current_value"]) for h in holdings)
    total_unrealized_pnl = sum(float(h["unrealized_pnl"]) for h in holdings)
    total_realized_pnl = sum(float(h["realized_pnl"]) for h in holdings)
    total_account_value = total_holdings_value + cash_balance

    unrealized_pnl_pct = round((total_unrealized_pnl / total_cost_basis) * 100, 2) if total_cost_basis > 0 else 0.0

    return {
        "account_id": account_id,
        "account_name": account["institution_name"],
        "account_type": account["account_type"],
        "currency": account["currency"],
        "cash_balance": cash_balance,
        "total_cost_basis": round(total_cost_basis, 2),
        "total_holdings_value": round(total_holdings_value, 2),
        "total_account_value": round(total_account_value, 2),
        "total_unrealized_pnl": round(total_unrealized_pnl, 2),
        "unrealized_pnl_pct": unrealized_pnl_pct,
        "total_realized_pnl": round(total_realized_pnl, 2),
        "total_pnl": round(total_unrealized_pnl + total_realized_pnl, 2),
        "holdings": holdings
    }


def calculate_user_portfolio_summary(
    user_id: int,
    cost_method: str = "AVERAGE",
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    accounts = get_user_accounts(user_id, active_only=True, db_path=db_path)
    
    total_cash = 0.0
    total_cost_basis = 0.0
    total_holdings_value = 0.0
    total_portfolio_value = 0.0
    total_unrealized_pnl = 0.0
    total_realized_pnl = 0.0
    
    account_summaries = []
    all_holdings = []

    for acc in accounts:
        acc_pnl = calculate_account_pnl(acc["id"], cost_method=cost_method, db_path=db_path)
        account_summaries.append(acc_pnl)
        
        total_cash += acc_pnl["cash_balance"]
        total_cost_basis += acc_pnl["total_cost_basis"]
        total_holdings_value += acc_pnl["total_holdings_value"]
        total_portfolio_value += acc_pnl["total_account_value"]
        total_unrealized_pnl += acc_pnl["total_unrealized_pnl"]
        total_realized_pnl += acc_pnl["total_realized_pnl"]
        all_holdings.extend(acc_pnl["holdings"])

    unrealized_pct = round((total_unrealized_pnl / total_cost_basis) * 100, 2) if total_cost_basis > 0 else 0.0

    total_liabilities = 0.0
    total_monthly_payments = 0.0
    try:
        from modules.portfolio_core.liability_engine import (
            get_total_liabilities_for_user,
            get_total_monthly_payments_for_user,
        )
        total_liabilities = get_total_liabilities_for_user(user_id, db_path=db_path)
        total_monthly_payments = get_total_monthly_payments_for_user(user_id, db_path=db_path)
    except Exception as e:
        logger.warning(f"Error getting liabilities summary for user {user_id}: {e}")

    net_worth = total_portfolio_value - total_liabilities

    return {
        "user_id": user_id,
        "total_portfolio_value": round(total_portfolio_value, 2),
        "total_cash": round(total_cash, 2),
        "total_cost_basis": round(total_cost_basis, 2),
        "total_holdings_value": round(total_holdings_value, 2),
        "total_liabilities": round(total_liabilities, 2),
        "net_worth": round(net_worth, 2),
        "total_monthly_payments": round(total_monthly_payments, 2),
        "total_unrealized_pnl": round(total_unrealized_pnl, 2),
        "total_unrealized_pnl_pct": unrealized_pct,
        "total_realized_pnl": round(total_realized_pnl, 2),
        "total_pnl": round(total_unrealized_pnl + total_realized_pnl, 2),
        "accounts_count": len(accounts),
        "accounts": account_summaries,
        "all_holdings": all_holdings
    }

