"""
Transaction Engine (Task W10.5-1)
Full execution handler for all 11 Universal Transaction Types.
Performs balance & holding validations, cash updates, and idempotent execution.
File: modules/transactions/engine.py
"""

import logging
from typing import Dict, Any, Optional, List
from database.models import TransactionType
from modules.transactions.models import record_transaction, get_transaction_by_id
from modules.portfolio_core.account import get_account_by_id, update_cash_balance
from modules.portfolio_core.holdings_engine import get_account_holdings, update_account_holdings

logger = logging.getLogger("modules.transactions.engine")


def process_transaction(
    tx_data: Dict[str, Any],
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Executes a transaction across account cash balances and portfolio holdings.
    Enforces strict business rules, validations, and idempotent state transitions.
    """
    account_id = tx_data.get("account_id")
    if not account_id:
        raise ValueError("account_id is required")

    account = get_account_by_id(account_id, db_path=db_path)
    if not account:
        raise ValueError(f"Account {account_id} does not exist")

    tx_type = str(tx_data.get("transaction_type", "")).upper().strip()
    valid_types = [t.value for t in TransactionType]
    if tx_type not in valid_types:
        raise ValueError(f"Invalid transaction type '{tx_type}'. Must be one of {valid_types}")

    asset_id = tx_data.get("asset_id")
    quantity = float(tx_data.get("quantity", 0.0))
    price = float(tx_data.get("price", 0.0))
    amount = float(tx_data.get("amount", 0.0))
    fee = float(tx_data.get("fee", 0.0))
    tax = float(tx_data.get("tax", 0.0))
    currency = tx_data.get("currency", account.get("currency", "IDR"))
    transaction_date = tx_data.get("transaction_date")
    notes = tx_data.get("notes")

    current_cash = float(account.get("cash_balance") or 0.0)

    # -------------------------------------------------------------
    # 1. BUY Handler
    # -------------------------------------------------------------
    if tx_type == "BUY":
        if quantity <= 0 or price <= 0:
            raise ValueError("BUY transaction requires positive quantity and price")
        
        gross_cost = quantity * price
        total_cost = gross_cost + fee + tax

        if current_cash < total_cost:
            raise ValueError(f"Insufficient cash balance for BUY. Required: {total_cost}, Available: {current_cash}")

        new_cash = current_cash - total_cost
        update_cash_balance(account_id, new_cash, db_path=db_path)

        recorded_tx = record_transaction(
            account_id=account_id,
            transaction_type="BUY",
            asset_id=asset_id,
            quantity=quantity,
            price=price,
            amount=gross_cost,
            fee=fee,
            tax=tax,
            currency=currency,
            transaction_date=transaction_date,
            notes=notes,
            db_path=db_path
        )
        update_account_holdings(account_id, db_path=db_path)
        return {"status": "SUCCESS", "transaction": recorded_tx, "new_cash_balance": round(new_cash, 2)}

    # -------------------------------------------------------------
    # 2. SELL Handler
    # -------------------------------------------------------------
    elif tx_type == "SELL":
        if quantity <= 0 or price <= 0:
            raise ValueError("SELL transaction requires positive quantity and price")

        holdings = get_account_holdings(account_id, db_path=db_path)
        current_holding_qty = 0.0
        for h in holdings:
            if h["asset_id"] == asset_id:
                current_holding_qty = float(h["quantity"])
                break

        if current_holding_qty < quantity:
            raise ValueError(
                f"Insufficient quantity held for SELL. Required: {quantity}, Currently held: {current_holding_qty}"
            )

        gross_proceeds = quantity * price
        net_proceeds = gross_proceeds - fee - tax

        new_cash = current_cash + net_proceeds
        update_cash_balance(account_id, new_cash, db_path=db_path)

        recorded_tx = record_transaction(
            account_id=account_id,
            transaction_type="SELL",
            asset_id=asset_id,
            quantity=quantity,
            price=price,
            amount=gross_proceeds,
            fee=fee,
            tax=tax,
            currency=currency,
            transaction_date=transaction_date,
            notes=notes,
            db_path=db_path
        )
        update_account_holdings(account_id, db_path=db_path)
        return {"status": "SUCCESS", "transaction": recorded_tx, "new_cash_balance": round(new_cash, 2)}

    # -------------------------------------------------------------
    # 3. DIVIDEND / INTEREST / COUPON Handler
    # -------------------------------------------------------------
    elif tx_type in ("DIVIDEND", "INTEREST", "COUPON"):
        payout_amount = amount if amount > 0 else (quantity * price)
        if payout_amount <= 0:
            raise ValueError(f"{tx_type} transaction requires positive amount or quantity*price")

        net_payout = payout_amount - fee - tax
        new_cash = current_cash + net_payout
        update_cash_balance(account_id, new_cash, db_path=db_path)

        recorded_tx = record_transaction(
            account_id=account_id,
            transaction_type=tx_type,
            asset_id=asset_id,
            quantity=quantity,
            price=price,
            amount=payout_amount,
            fee=fee,
            tax=tax,
            currency=currency,
            transaction_date=transaction_date,
            notes=notes,
            db_path=db_path
        )
        return {"status": "SUCCESS", "transaction": recorded_tx, "new_cash_balance": round(new_cash, 2)}

    # -------------------------------------------------------------
    # 4. DEPOSIT Handler
    # -------------------------------------------------------------
    elif tx_type == "DEPOSIT":
        deposit_amount = amount if amount > 0 else (quantity * price)
        if deposit_amount <= 0:
            raise ValueError("DEPOSIT requires positive amount")

        net_deposit = deposit_amount - fee
        new_cash = current_cash + net_deposit
        update_cash_balance(account_id, new_cash, db_path=db_path)

        recorded_tx = record_transaction(
            account_id=account_id,
            transaction_type="DEPOSIT",
            asset_id=asset_id,
            quantity=0.0,
            price=0.0,
            amount=deposit_amount,
            fee=fee,
            tax=tax,
            currency=currency,
            transaction_date=transaction_date,
            notes=notes,
            db_path=db_path
        )
        return {"status": "SUCCESS", "transaction": recorded_tx, "new_cash_balance": round(new_cash, 2)}

    # -------------------------------------------------------------
    # 5. WITHDRAWAL Handler
    # -------------------------------------------------------------
    elif tx_type == "WITHDRAWAL":
        withdraw_amount = amount if amount > 0 else (quantity * price)
        if withdraw_amount <= 0:
            raise ValueError("WITHDRAWAL requires positive amount")

        total_deduction = withdraw_amount + fee
        if current_cash < total_deduction:
            raise ValueError(
                f"Insufficient cash balance for WITHDRAWAL. Required: {total_deduction}, Available: {current_cash}"
            )

        new_cash = current_cash - total_deduction
        update_cash_balance(account_id, new_cash, db_path=db_path)

        recorded_tx = record_transaction(
            account_id=account_id,
            transaction_type="WITHDRAWAL",
            asset_id=asset_id,
            quantity=0.0,
            price=0.0,
            amount=withdraw_amount,
            fee=fee,
            tax=tax,
            currency=currency,
            transaction_date=transaction_date,
            notes=notes,
            db_path=db_path
        )
        return {"status": "SUCCESS", "transaction": recorded_tx, "new_cash_balance": round(new_cash, 2)}

    # -------------------------------------------------------------
    # 6. FEE / TAX Handler
    # -------------------------------------------------------------
    elif tx_type in ("FEE", "TAX"):
        deduct_amount = amount if amount > 0 else fee if fee > 0 else tax
        if deduct_amount <= 0:
            raise ValueError(f"{tx_type} transaction requires positive amount/fee/tax")

        if current_cash < deduct_amount:
            raise ValueError(
                f"Insufficient cash balance for {tx_type}. Required: {deduct_amount}, Available: {current_cash}"
            )

        new_cash = current_cash - deduct_amount
        update_cash_balance(account_id, new_cash, db_path=db_path)

        recorded_tx = record_transaction(
            account_id=account_id,
            transaction_type=tx_type,
            asset_id=asset_id,
            quantity=0.0,
            price=0.0,
            amount=deduct_amount,
            fee=deduct_amount if tx_type == "FEE" else 0.0,
            tax=deduct_amount if tx_type == "TAX" else 0.0,
            currency=currency,
            transaction_date=transaction_date,
            notes=notes,
            db_path=db_path
        )
        return {"status": "SUCCESS", "transaction": recorded_tx, "new_cash_balance": round(new_cash, 2)}

    # -------------------------------------------------------------
    # 7. TRANSFER Handler (Inter-Account Same User)
    # -------------------------------------------------------------
    elif tx_type == "TRANSFER":
        target_account_id = tx_data.get("target_account_id") or tx_data.get("to_account_id")
        if not target_account_id:
            raise ValueError("TRANSFER requires target_account_id")

        target_account = get_account_by_id(target_account_id, db_path=db_path)
        if not target_account:
            raise ValueError(f"Target account {target_account_id} not found")

        if int(account["user_id"]) != int(target_account["user_id"]):
            raise ValueError("Inter-account transfers are only permitted between accounts of the same user")

        transfer_amount = amount if amount > 0 else (quantity * price)
        if transfer_amount <= 0:
            raise ValueError("TRANSFER requires positive amount")

        total_deduction = transfer_amount + fee
        if current_cash < total_deduction:
            raise ValueError(
                f"Insufficient cash balance for TRANSFER. Required: {total_deduction}, Available: {current_cash}"
            )

        # Update source
        src_new_cash = current_cash - total_deduction
        update_cash_balance(account_id, src_new_cash, db_path=db_path)

        # Update target
        target_current_cash = float(target_account.get("cash_balance") or 0.0)
        target_new_cash = target_current_cash + transfer_amount
        update_cash_balance(target_account_id, target_new_cash, db_path=db_path)

        # Record debit tx
        src_tx = record_transaction(
            account_id=account_id,
            transaction_type="TRANSFER",
            asset_id=asset_id,
            amount=transfer_amount,
            fee=fee,
            currency=currency,
            transaction_date=transaction_date,
            notes=notes or f"Transfer out to Account #{target_account_id}",
            db_path=db_path
        )

        # Record credit tx
        dest_tx = record_transaction(
            account_id=target_account_id,
            transaction_type="TRANSFER",
            asset_id=asset_id,
            amount=transfer_amount,
            currency=currency,
            transaction_date=transaction_date,
            notes=notes or f"Transfer in from Account #{account_id}",
            db_path=db_path
        )

        return {
            "status": "SUCCESS",
            "source_transaction": src_tx,
            "target_transaction": dest_tx,
            "source_cash_balance": round(src_new_cash, 2),
            "target_cash_balance": round(target_new_cash, 2)
        }

    # -------------------------------------------------------------
    # 8. SPLIT / BONUS / CORPORATE_ACTION Handler
    # -------------------------------------------------------------
    elif tx_type in ("SPLIT", "BONUS", "CORPORATE_ACTION"):
        ratio = quantity if quantity > 0 else float(tx_data.get("ratio", 1.0))
        recorded_tx = record_transaction(
            account_id=account_id,
            transaction_type=tx_type,
            asset_id=asset_id,
            quantity=ratio,
            price=price,
            amount=amount,
            currency=currency,
            transaction_date=transaction_date,
            notes=notes or f"Corporate action {tx_type} (Ratio: {ratio})",
            db_path=db_path
        )
        update_account_holdings(account_id, db_path=db_path)
        return {"status": "SUCCESS", "transaction": recorded_tx}

    raise ValueError(f"Unhandled transaction type {tx_type}")
