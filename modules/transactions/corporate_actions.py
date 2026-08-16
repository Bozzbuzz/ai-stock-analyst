"""
Corporate Actions Engine (Task W10.5-2)
Handles stock split, reverse split, right issue, bonus share, cash dividend, and stock dividend.
Preserves historical cost basis and maintains accurate lot-level integrity.
File: modules/transactions/corporate_actions.py
"""

import logging
from typing import Dict, Any, Optional
from database.db import get_db_connection
from modules.transactions.models import record_transaction
from modules.portfolio_core.account import get_account_by_id, update_cash_balance
from modules.portfolio_core.holdings_engine import get_account_holdings, update_account_holdings

logger = logging.getLogger("modules.transactions.corporate_actions")


def process_stock_split(
    account_id: int,
    asset_id: int,
    split_from: float,
    split_to: float,
    split_date: Optional[str] = None,
    notes: Optional[str] = None,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Processes a stock split (e.g. 1:2 or 1:5).
    Multiplies quantity and adjusts per-share cost basis proportionally. Total cost basis is unchanged.
    """
    if split_from <= 0 or split_to <= 0:
        raise ValueError("split_from and split_to must be positive numbers")
    
    ratio = float(split_to) / float(split_from)
    tx_notes = notes or f"Stock split {split_from}:{split_to} (Multiplier: {ratio})"

    tx = record_transaction(
        account_id=account_id,
        transaction_type="SPLIT",
        asset_id=asset_id,
        quantity=ratio,
        price=0.0,
        amount=0.0,
        transaction_date=split_date,
        notes=tx_notes,
        db_path=db_path
    )

    update_account_holdings(account_id, db_path=db_path)
    return {
        "status": "SUCCESS",
        "action": "STOCK_SPLIT",
        "ratio": ratio,
        "transaction": tx
    }


def process_reverse_split(
    account_id: int,
    asset_id: int,
    reverse_from: float,
    reverse_to: float,
    date: Optional[str] = None,
    notes: Optional[str] = None,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Processes a reverse stock split (e.g. 5:1).
    Consolidates shares and scales per-share cost basis up. Total cost basis is unchanged.
    """
    if reverse_from <= 0 or reverse_to <= 0:
        raise ValueError("reverse_from and reverse_to must be positive numbers")

    ratio = float(reverse_to) / float(reverse_from)
    tx_notes = notes or f"Reverse split {reverse_from}:{reverse_to} (Multiplier: {ratio})"

    tx = record_transaction(
        account_id=account_id,
        transaction_type="SPLIT",
        asset_id=asset_id,
        quantity=ratio,
        price=0.0,
        amount=0.0,
        transaction_date=date,
        notes=tx_notes,
        db_path=db_path
    )

    update_account_holdings(account_id, db_path=db_path)
    return {
        "status": "SUCCESS",
        "action": "REVERSE_SPLIT",
        "ratio": ratio,
        "transaction": tx
    }


def process_bonus_shares(
    account_id: int,
    asset_id: int,
    bonus_ratio: float,
    date: Optional[str] = None,
    notes: Optional[str] = None,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Processes bonus share distribution (e.g. 0.5 bonus = 1 bonus for every 2 held).
    Increases total quantity while maintaining overall cost basis.
    """
    if bonus_ratio <= 0:
        raise ValueError("bonus_ratio must be a positive number")

    multiplier_ratio = 1.0 + float(bonus_ratio)
    tx_notes = notes or f"Bonus share distribution ratio {bonus_ratio} (Multiplier: {multiplier_ratio})"

    tx = record_transaction(
        account_id=account_id,
        transaction_type="BONUS",
        asset_id=asset_id,
        quantity=multiplier_ratio,
        price=0.0,
        amount=0.0,
        transaction_date=date,
        notes=tx_notes,
        db_path=db_path
    )

    update_account_holdings(account_id, db_path=db_path)
    return {
        "status": "SUCCESS",
        "action": "BONUS_SHARES",
        "multiplier_ratio": multiplier_ratio,
        "transaction": tx
    }


def process_cash_dividend(
    account_id: int,
    asset_id: int,
    dividend_per_share: float,
    tax_pct: float = 0.0,
    date: Optional[str] = None,
    notes: Optional[str] = None,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Processes a cash dividend payout based on current shares held.
    Credits net cash to account balance and logs dividend + withholding tax.
    """
    if dividend_per_share <= 0:
        raise ValueError("dividend_per_share must be positive")

    holdings = get_account_holdings(account_id, db_path=db_path)
    held_qty = 0.0
    for h in holdings:
        if h["asset_id"] == asset_id:
            held_qty = float(h["quantity"])
            break

    if held_qty <= 0:
        raise ValueError(f"No active holdings found for asset {asset_id} in account {account_id}")

    total_gross = round(held_qty * dividend_per_share, 2)
    tax_amount = round(total_gross * (tax_pct / 100.0), 2) if tax_pct > 0 else 0.0
    net_payout = round(total_gross - tax_amount, 2)

    # Update account cash balance
    account = get_account_by_id(account_id, db_path=db_path)
    if not account:
        raise ValueError(f"Account {account_id} not found")
    
    current_cash = float(account.get("cash_balance") or 0.0)
    update_cash_balance(account_id, current_cash + net_payout, db_path=db_path)

    tx_notes = notes or f"Cash dividend @ {dividend_per_share}/sh for {held_qty} shares (Tax: {tax_amount})"
    tx = record_transaction(
        account_id=account_id,
        transaction_type="DIVIDEND",
        asset_id=asset_id,
        quantity=held_qty,
        price=dividend_per_share,
        amount=total_gross,
        tax=tax_amount,
        transaction_date=date,
        notes=tx_notes,
        db_path=db_path
    )

    return {
        "status": "SUCCESS",
        "action": "CASH_DIVIDEND",
        "gross_dividend": total_gross,
        "tax": tax_amount,
        "net_payout": net_payout,
        "transaction": tx
    }


def process_stock_dividend(
    account_id: int,
    asset_id: int,
    dividend_ratio: float,
    date: Optional[str] = None,
    notes: Optional[str] = None,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Processes a stock dividend. Same accounting treatment as bonus shares.
    """
    return process_bonus_shares(
        account_id=account_id,
        asset_id=asset_id,
        bonus_ratio=dividend_ratio,
        date=date,
        notes=notes or f"Stock dividend distribution ratio {dividend_ratio}",
        db_path=db_path
    )


def process_right_issue(
    account_id: int,
    asset_id: int,
    exercise_price: float,
    quantity_exercised: float,
    fee: float = 0.0,
    date: Optional[str] = None,
    notes: Optional[str] = None,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Processes exercising right issue shares. Deducts cash and adds shares to holding.
    """
    if exercise_price <= 0 or quantity_exercised <= 0:
        raise ValueError("exercise_price and quantity_exercised must be positive")

    total_cost = round((quantity_exercised * exercise_price) + fee, 2)
    account = get_account_by_id(account_id, db_path=db_path)
    if not account:
        raise ValueError(f"Account {account_id} not found")

    current_cash = float(account.get("cash_balance") or 0.0)
    if current_cash < total_cost:
        raise ValueError(f"Insufficient cash balance for right issue. Required: {total_cost}, Available: {current_cash}")

    update_cash_balance(account_id, current_cash - total_cost, db_path=db_path)

    tx_notes = notes or f"Right issue exercise: {quantity_exercised} shares @ {exercise_price}"
    tx = record_transaction(
        account_id=account_id,
        transaction_type="BUY",
        asset_id=asset_id,
        quantity=quantity_exercised,
        price=exercise_price,
        amount=quantity_exercised * exercise_price,
        fee=fee,
        transaction_date=date,
        notes=tx_notes,
        db_path=db_path
    )

    update_account_holdings(account_id, db_path=db_path)
    return {
        "status": "SUCCESS",
        "action": "RIGHT_ISSUE_EXERCISE",
        "quantity_exercised": quantity_exercised,
        "total_cost": total_cost,
        "transaction": tx
    }
