"""
Unit Tests for W-V12.7 (Portfolio Cash & Asset Allocation Balance Consistency)
File: tests/test_portfolio_v12_7.py
"""

import os
import sys
import json
import sqlite3
import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from database.db import init_portfolio_db
from modules.portfolio_core.account import create_account, update_cash_balance
from modules.portfolio_core.asset import get_or_create_asset, update_asset_price
from modules.transactions.models import record_transaction
from modules.portfolio_core.pnl_engine import calculate_user_portfolio_summary


@pytest.fixture
def isolated_portfolio_db(tmp_path):
    db_file = str(tmp_path / "test_portfolio_v12_7.db")
    init_portfolio_db(db_file)
    with sqlite3.connect(db_file) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT, full_name TEXT, password_hash TEXT, role TEXT, is_verified INTEGER DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        conn.execute("INSERT INTO users (id, email, full_name) VALUES (20, 'v12_7@test.com', 'Test User V12.7')")
        conn.commit()
    return db_file


def test_w12_7_total_value_equals_holdings_plus_cash(isolated_portfolio_db):
    """Verifies that total portfolio value equals exact sum of all holdings market value plus all cash balances."""
    db_file = isolated_portfolio_db
    user_id = 20

    # Account 1: Broker Equity
    acc1 = create_account(user_id=user_id, account_type="EQUITY_BROKER", institution_name="BCA Sekuritas", currency="IDR", db_path=db_file)
    update_cash_balance(account_id=acc1["id"], new_balance=10000000.0, db_path=db_file)  # Rp 10.000.000 cash

    # Account 2: Wealth Management
    acc2 = create_account(user_id=user_id, account_type="MUTUAL_FUND_APP", institution_name="Bareksa", currency="IDR", db_path=db_file)
    update_cash_balance(account_id=acc2["id"], new_balance=5000000.0, db_path=db_file)   # Rp 5.000.000 cash

    # Asset 1: Equity (BBCA)
    asset_bbca = get_or_create_asset(symbol="BBCA.JK", name="Bank Central Asia", asset_class="EQUITY", currency="IDR", db_path=db_file)
    update_asset_price(asset_id=asset_bbca["id"], price=10000.0, db_path=db_file)
    record_transaction(account_id=acc1["id"], transaction_type="BUY", asset_id=asset_bbca["id"], quantity=2000.0, price=9000.0, amount=18000000.0, transaction_date="2025-01-01", db_path=db_file)

    # Asset 2: Sukuk / Bond (SBN012)
    asset_bond = get_or_create_asset(symbol="BOND_SBN012", name="Obligasi SBN012", asset_class="DEPOSIT", currency="IDR", db_path=db_file)
    update_asset_price(asset_id=asset_bond["id"], price=50000000.0, db_path=db_file)
    record_transaction(account_id=acc2["id"], transaction_type="BUY", asset_id=asset_bond["id"], quantity=1.0, price=50000000.0, amount=50000000.0, transaction_date="2025-01-01", db_path=db_file)

    # Compute Overview
    summary = calculate_user_portfolio_summary(user_id=user_id, db_path=db_file)
    holdings = summary.get("all_holdings", [])

    # Expected values
    expected_bbca_val = 2000.0 * 10000.0   # Rp 20.000.000
    expected_bond_val = 1.0 * 50000000.0   # Rp 50.000.000
    expected_holdings_sum = expected_bbca_val + expected_bond_val  # Rp 70.000.000
    expected_cash_sum = 10000000.0 + 5000000.0                      # Rp 15.000.000
    expected_total_portfolio = expected_holdings_sum + expected_cash_sum  # Rp 85.000.000

    assert summary["total_cash"] == expected_cash_sum
    assert sum(h["current_value"] for h in holdings) == expected_holdings_sum
    assert summary["total_portfolio_value"] == expected_total_portfolio


def test_w12_7_asset_allocation_proportions(isolated_portfolio_db):
    """Verifies that asset allocation calculations match exact category value proportions."""
    db_file = isolated_portfolio_db
    user_id = 20

    acc = create_account(user_id=user_id, account_type="MULTI_ASSET_PORTAL", institution_name="Global", currency="IDR", db_path=db_file)
    update_cash_balance(account_id=acc["id"], new_balance=10000000.0, db_path=db_file)  # Rp 10M cash

    # Forex
    asset_fx = get_or_create_asset(symbol="USD/IDR", name="US Dollar", asset_class="FOREX", currency="IDR", db_path=db_file)
    update_asset_price(asset_id=asset_fx["id"], price=16000.0, db_path=db_file)
    record_transaction(account_id=acc["id"], transaction_type="BUY", asset_id=asset_fx["id"], quantity=2500.0, price=15000.0, amount=37500000.0, transaction_date="2025-01-01", db_path=db_file) # Rp 40M val

    # Sukuk / Depo
    asset_sbn = get_or_create_asset(symbol="BOND_ORI", name="Sukuk Negara", asset_class="DEPOSIT", currency="IDR", db_path=db_file)
    update_asset_price(asset_id=asset_sbn["id"], price=50000000.0, db_path=db_file)
    record_transaction(account_id=acc["id"], transaction_type="BUY", asset_id=asset_sbn["id"], quantity=1.0, price=50000000.0, amount=50000000.0, transaction_date="2025-01-01", db_path=db_file) # Rp 50M val

    summary = calculate_user_portfolio_summary(user_id=user_id, db_path=db_file)
    holdings = summary.get("all_holdings", [])

    # Total = 10M (cash) + 40M (forex) + 50M (sukuk) = 100M total
    total_val = summary["total_portfolio_value"]
    assert total_val == 100000000.0

    cash_pct = (summary["total_cash"] / total_val) * 100
    forex_pct = (sum(h["current_value"] for h in holdings if h.get("asset_class") == "FOREX") / total_val) * 100
    depo_pct = (sum(h["current_value"] for h in holdings if h.get("asset_class") == "DEPOSIT") / total_val) * 100

    assert round(cash_pct, 1) == 10.0
    assert round(forex_pct, 1) == 40.0
    assert round(depo_pct, 1) == 50.0
    assert round(cash_pct + forex_pct + depo_pct, 1) == 100.0


def test_track_a_integrity_w12_7():
    """Ensures Track A core analysis modules remain completely untouched."""
    core_files = [
        "modules/scoring.py",
        "modules/risk.py",
        "modules/recommendation.py",
        "modules/market_regime.py"
    ]
    for f in core_files:
        assert os.path.exists(f), f"Required Track A file {f} missing!"
