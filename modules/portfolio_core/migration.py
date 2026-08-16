"""
Legacy Portfolio Migration Module (Task W12.2-1)
Migrates legacy data/portfolio.json into W-V10 database schema.
File: modules/portfolio_core/migration.py
"""

import os
import json
import logging
from typing import Optional, Dict, Any

from database.db import get_db_connection, init_portfolio_db
from modules.portfolio_core.account import create_account, get_user_accounts, update_cash_balance
from modules.portfolio_core.asset import get_or_create_asset, update_asset_price
from modules.transactions.models import record_transaction, get_account_transactions
from modules.portfolio_core.holdings_engine import update_account_holdings
from modules.portfolio_core.snapshot_engine import create_portfolio_snapshot

logger = logging.getLogger("modules.portfolio_core.migration")


def migrate_legacy_portfolio(
    json_path: Optional[str] = None,
    db_path: Optional[str] = None,
    target_user_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Migrates legacy portfolio.json data into the W-V10 database.
    If target_user_id is None, migrates for all registered users in users.db (or user_id=1 as default).
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    target_json = json_path or os.path.join(base_dir, "data", "portfolio.json")
    if not os.path.exists(target_json):
        logger.warning(f"Legacy portfolio file not found at {target_json}")
        return {"status": "SKIPPED", "message": f"File not found: {target_json}"}

    with open(target_json, "r", encoding="utf-8") as f:
        legacy_data = json.load(f)

    # Initialize tables if needed
    init_portfolio_db(db_path=db_path)

    # Determine user IDs to migrate
    conn = get_db_connection(db_path=db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id FROM users")
        rows = cursor.fetchall()
        user_ids = [r["id"] for r in rows] if rows else [1]
    except Exception:
        user_ids = [1]
    finally:
        conn.close()

    if target_user_id is not None:
        user_ids = [target_user_id]

    migration_results = {}

    for user_id in user_ids:
        logger.info(f"Starting legacy migration for user_id={user_id}...")
        result = _migrate_single_user(user_id, legacy_data, db_path=db_path)
        migration_results[user_id] = result
        logger.info(f"User {user_id} migration completed: {result['transactions_created']} transactions created.")

    return {
        "status": "SUCCESS",
        "migrated_users_count": len(user_ids),
        "results": migration_results
    }


def _migrate_single_user(
    user_id: int,
    data: Dict[str, Any],
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """Migrates a single user's portfolio data into accounts, assets, transactions."""
    existing_accounts = get_user_accounts(user_id, active_only=True, db_path=db_path)
    acc_map: Dict[str, Dict[str, Any]] = {a["institution_name"]: a for a in existing_accounts}

    # 1. Setup Equity Broker Account
    eq_acc_name = "BCA Sekuritas"
    if eq_acc_name not in acc_map:
        eq_acc = create_account(user_id, "EQUITY_BROKER", eq_acc_name, currency="IDR", db_path=db_path)
    else:
        eq_acc = acc_map[eq_acc_name]

    # 2. Setup Banking & Fixed Income Account
    bank_acc_name = "BCA Wealth Management"
    if bank_acc_name not in acc_map:
        bank_acc = create_account(user_id, "BANK_DEPOSIT", bank_acc_name, currency="IDR", db_path=db_path)
    else:
        bank_acc = acc_map[bank_acc_name]

    # 3. Setup Crypto Exchange Account
    crypto_acc_name = "Indodax Exchange"
    if crypto_acc_name not in acc_map:
        crypto_acc = create_account(user_id, "CRYPTO_EXCHANGE", crypto_acc_name, currency="IDR", db_path=db_path)
    else:
        crypto_acc = acc_map[crypto_acc_name]

    txs_created = 0

    # 4. Migrate RDN Cash Balance
    rdn_total = float(data.get("rdn_balance", 0.0))
    for rdn in data.get("rdn_accounts", []):
        rdn_total = max(rdn_total, float(rdn.get("balance", 0.0)))
    if rdn_total > 0:
        update_cash_balance(eq_acc["id"], rdn_total, db_path=db_path)

    # Helper: Check existing transactions to ensure idempotency
    existing_eq_txs = get_account_transactions(eq_acc["id"], limit=5000, db_path=db_path)
    existing_bank_txs = get_account_transactions(bank_acc["id"], limit=5000, db_path=db_path)
    existing_crypto_txs = get_account_transactions(crypto_acc["id"], limit=5000, db_path=db_path)

    def is_duplicate(tx_list, symbol, qty, date_str):
        for t in tx_list:
            sym = t.get("asset_symbol") or t.get("symbol")
            if sym == symbol and abs(float(t.get("quantity", 0)) - qty) < 1e-4:
                return True
        return False

    # 5. Migrate Stocks
    for s in data.get("stocks", []):
        raw_ticker = s.get("ticker", "").strip().upper()
        if not raw_ticker:
            continue
        symbol = raw_ticker if "." in raw_ticker else f"{raw_ticker}.JK"
        shares = float(s.get("shares", 0.0))
        avg_price = float(s.get("avg_price", 0.0))
        buy_date = s.get("buy_date", "2025-01-01")

        if shares > 0 and not is_duplicate(existing_eq_txs, symbol, shares, buy_date):
            asset = get_or_create_asset(symbol, asset_class="EQUITY", name=f"Saham {raw_ticker}", db_path=db_path)
            if avg_price > 0:
                update_asset_price(asset["id"], avg_price, db_path=db_path)
            
            record_transaction(
                account_id=eq_acc["id"],
                transaction_type="BUY",
                asset_id=asset["id"],
                quantity=shares,
                price=avg_price,
                amount=shares * avg_price,
                transaction_date=buy_date,
                notes=f"Migrated from legacy portfolio: {raw_ticker}",
                db_path=db_path
            )
            txs_created += 1

    # 6. Migrate Bonds (Sukuk / SBN)
    for b in data.get("bonds", []):
        b_name = b.get("name", "SBN").strip().upper()
        val = float(b.get("value", 0.0))
        buy_date = b.get("buy_date", "2024-10-15")
        symbol = f"BOND_{b_name}"

        if val > 0 and not is_duplicate(existing_bank_txs, symbol, 1.0, buy_date):
            asset = get_or_create_asset(symbol, asset_class="DEPOSIT", name=f"Obligasi Negara {b_name}", db_path=db_path)
            update_asset_price(asset["id"], val, db_path=db_path)

            record_transaction(
                account_id=bank_acc["id"],
                transaction_type="BUY",
                asset_id=asset["id"],
                quantity=1.0,
                price=val,
                amount=val,
                transaction_date=buy_date,
                notes=f"Migrated legacy SBN/Bonds: {b_name} (Coupon: {b.get('coupon_rate', 0)}%)",
                db_path=db_path
            )
            txs_created += 1

    # 7. Migrate Bank Deposits
    for d in data.get("deposits", []):
        bank_name = d.get("bank", "BCA").strip()
        val = float(d.get("value", 0.0))
        buy_date = d.get("buy_date", "2025-03-01")
        symbol = f"DEP_{bank_name.replace(' ', '_').upper()}"

        if val > 0 and not is_duplicate(existing_bank_txs, symbol, 1.0, buy_date):
            asset = get_or_create_asset(symbol, asset_class="DEPOSIT", name=f"Deposito Berjangka {bank_name}", db_path=db_path)
            update_asset_price(asset["id"], val, db_path=db_path)

            record_transaction(
                account_id=bank_acc["id"],
                transaction_type="BUY",
                asset_id=asset["id"],
                quantity=1.0,
                price=val,
                amount=val,
                transaction_date=buy_date,
                notes=f"Migrated legacy Deposito: {bank_name} (APY: {d.get('apy', 0)}%)",
                db_path=db_path
            )
            txs_created += 1

    # 8. Migrate Forex USD
    usd_val = float(data.get("forex_usd", 0.0))
    if usd_val > 0:
        symbol = "USD/IDR"
        buy_date = data.get("forex_buy_date", "2025-02-15")
        rate = 16200.0  # Baseline exchange rate proxy
        if not is_duplicate(existing_bank_txs, symbol, usd_val, buy_date):
            asset = get_or_create_asset(symbol, asset_class="FOREX", name="US Dollar Cash", db_path=db_path)
            update_asset_price(asset["id"], rate, db_path=db_path)

            record_transaction(
                account_id=bank_acc["id"],
                transaction_type="BUY",
                asset_id=asset["id"],
                quantity=usd_val,
                price=rate,
                amount=usd_val * rate,
                transaction_date=buy_date,
                notes="Migrated legacy Valas USD holding",
                db_path=db_path
            )
            txs_created += 1

    # 9. Migrate Crypto
    for c in data.get("crypto", []):
        coin = c.get("coin", "").strip().upper()
        amount = float(c.get("amount", 0.0))
        avg_price = float(c.get("avg_price", 0.0))
        buy_date = c.get("buy_date", "2025-01-01")
        if amount > 0 and coin and not is_duplicate(existing_crypto_txs, coin, amount, buy_date):
            asset = get_or_create_asset(coin, asset_class="CRYPTO", name=f"Crypto {coin}", db_path=db_path)
            if avg_price > 0:
                update_asset_price(asset["id"], avg_price, db_path=db_path)

            record_transaction(
                account_id=crypto_acc["id"],
                transaction_type="BUY",
                asset_id=asset["id"],
                quantity=amount,
                price=avg_price,
                amount=amount * avg_price,
                transaction_date=buy_date,
                notes=f"Migrated legacy crypto: {coin}",
                db_path=db_path
            )
            txs_created += 1

    # 10. Recalculate holdings for all accounts
    update_account_holdings(eq_acc["id"], db_path=db_path)
    update_account_holdings(bank_acc["id"], db_path=db_path)
    update_account_holdings(crypto_acc["id"], db_path=db_path)

    # 11. Generate initial portfolio snapshot
    create_portfolio_snapshot(user_id, db_path=db_path)

    return {
        "user_id": user_id,
        "accounts_configured": [eq_acc["id"], bank_acc["id"], crypto_acc["id"]],
        "transactions_created": txs_created
    }
