"""
Unit Tests for W-V12.3 (Portfolio Live Price, Edit, Lot Input, and Accrual)
File: tests/test_portfolio_v12_3.py
"""

import os
import sys
import pytest
import sqlite3

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import database.db
from web_app import app
from database.db import get_db_connection, init_portfolio_db
from modules.portfolio_core.account import create_account
from modules.portfolio_core.asset import get_or_create_asset, update_asset_price
from modules.transactions.models import record_transaction
from modules.portfolio_core.holdings_engine import update_account_holdings, edit_holding_position
from modules.portfolio_core.price_refresh import _calculate_accrued_price


@pytest.fixture
def setup_db(tmp_path, monkeypatch):
    """Sets up an isolated SQLite database and monkeypatches database connection."""
    db_file = str(tmp_path / "test_v12_3.db")
    app.config['TESTING'] = True

    monkeypatch.setattr(database.db, "DB_PATH", db_file)
    if hasattr(database.db, "get_db_connection"):
        orig_get_db = database.db.get_db_connection
        monkeypatch.setattr(database.db, "get_db_connection", lambda db_path=None: orig_get_db(db_path or db_file))

    init_portfolio_db(db_path=db_file)
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT,
            full_name TEXT,
            provider TEXT DEFAULT 'email',
            role TEXT DEFAULT 'free',
            email_verified INTEGER DEFAULT 0,
            verification_code TEXT,
            reset_token TEXT,
            reset_token_expires TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            last_login_at TEXT,
            failed_attempts INTEGER DEFAULT 0,
            locked_until TEXT
        );
    """)
    cursor.execute("INSERT OR REPLACE INTO users (id, email, full_name) VALUES (10, 'v12_3@test.com', 'Test V12.3')")
    conn.commit()
    conn.close()

    client = app.test_client()
    with client.session_transaction() as sess:
        sess['user_id'] = 10
        sess['user_email'] = 'v12_3@test.com'
        sess['user_name'] = 'Test V12.3'

    return client, db_file


def test_fixed_income_accrual_calculation(setup_db):
    _, db_file = setup_db
    acc = create_account(user_id=10, account_type="BANK_DEPOSIT", institution_name="BCA WM", db_path=db_file)
    asset = get_or_create_asset("BOND_SBN012", asset_class="DEPOSIT", name="Obligasi SBN012", db_path=db_file)
    update_asset_price(asset["id"], 100000000.0, db_path=db_file)

    record_transaction(
        account_id=acc["id"],
        transaction_type="BUY",
        asset_id=asset["id"],
        quantity=1.0,
        price=100000000.0,
        amount=100000000.0,
        transaction_date="2024-01-01",
        notes="SBN012 (Coupon: 6.0%)",
        db_path=db_file
    )

    accrued_price = _calculate_accrued_price(asset["id"], [acc["id"]], db_path=db_file)
    assert isinstance(accrued_price, float)
    assert accrued_price > 100000000.0
    assert accrued_price >= 110000000.0


def test_edit_holding_position(setup_db):
    _, db_file = setup_db
    acc = create_account(user_id=10, account_type="EQUITY_BROKER", institution_name="Mandiri Sekuritas", db_path=db_file)
    asset = get_or_create_asset("BBCA.JK", asset_class="EQUITY", name="Bank Central Asia", db_path=db_file)
    update_asset_price(asset["id"], 9000.0, db_path=db_file)

    record_transaction(
        account_id=acc["id"],
        transaction_type="BUY",
        asset_id=asset["id"],
        quantity=1000.0,
        price=8000.0,
        amount=8000000.0,
        transaction_date="2025-01-01",
        db_path=db_file
    )
    update_account_holdings(acc["id"], db_path=db_file)

    res = edit_holding_position(acc["id"], asset["id"], new_quantity=2000.0, new_average_cost=8500.0, db_path=db_file)
    assert res["success"] is True
    holding = res["holding"]
    assert holding["quantity"] == 2000.0
    assert holding["average_cost"] == 8500.0
    assert holding["total_cost_basis"] == 17000000.0


def test_edit_holding_api_endpoint(setup_db):
    client, db_file = setup_db
    acc = create_account(user_id=10, account_type="EQUITY_BROKER", institution_name="Mirae", db_path=db_file)
    asset = get_or_create_asset("TLKM.JK", asset_class="EQUITY", name="Telkom Indonesia", db_path=db_file)

    record_transaction(
        account_id=acc["id"],
        transaction_type="BUY",
        asset_id=asset["id"],
        quantity=500.0,
        price=3000.0,
        amount=1500000.0,
        db_path=db_file
    )
    update_account_holdings(acc["id"], db_path=db_file)

    payload = {
        "account_id": acc["id"],
        "asset_id": asset["id"],
        "quantity": 1500.0,
        "average_cost": 3200.0
    }
    res = client.post('/api/portfolio/v10/holdings/edit', json=payload)
    assert res.status_code == 200
    data = res.get_json()
    assert data.get("success") is True
    assert data["holding"]["quantity"] == 1500.0
    assert data["holding"]["average_cost"] == 3200.0


def test_add_transaction_lot_conversion_or_direct(setup_db):
    client, db_file = setup_db
    acc = create_account(user_id=10, account_type="EQUITY_BROKER", institution_name="BCA Sekuritas", db_path=db_file)

    payload = {
        "account_id": acc["id"],
        "transaction_type": "BUY",
        "symbol": "BBRI.JK",
        "asset_class": "EQUITY",
        "quantity": 500.0,  # 5 lots * 100 lembar
        "price": 4500.0,
        "amount": 2250000.0,
        "notes": "Added from UI: BBRI.JK (5 lot)"
    }
    res = client.post('/api/portfolio/v10/transactions/add', json=payload)
    assert res.status_code == 200
    data = res.get_json()
    assert data.get("success") is True

    holdings = client.get('/api/portfolio/v10/holdings').get_json()["holdings"]
    bbri_holding = next(h for h in holdings if h["symbol"] == "BBRI.JK")
    assert bbri_holding["quantity"] == 500.0
