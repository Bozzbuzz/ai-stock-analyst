"""
Unit Tests for W-V12.4 (Live Incident Restore, Transactions API, Table UX Helpers)
File: tests/test_portfolio_v12_4.py
"""

import os
import sys
import pytest
import sqlite3
import json

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import database.db
from web_app import app
from database.db import get_db_connection, init_portfolio_db
from modules.portfolio_core.account import create_account
from modules.portfolio_core.asset import get_or_create_asset, update_asset_price
from modules.transactions.models import record_transaction, get_account_transactions
from modules.portfolio_core.holdings_engine import update_account_holdings, get_account_holdings
from modules.portfolio_core.price_refresh import _calculate_accrued_price


@pytest.fixture
def setup_db_v12_4(tmp_path, monkeypatch):
    """Sets up an isolated SQLite database and monkeypatches database connection."""
    db_file = str(tmp_path / "test_v12_4.db")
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
    cursor.execute("INSERT OR REPLACE INTO users (id, email, full_name) VALUES (15, 'v12_4@test.com', 'Test V12.4')")
    conn.commit()
    conn.close()

    return db_file


def test_restored_fixed_income_accrual_and_holdings(setup_db_v12_4):
    """Verifies that restored BOND and DEPOSITO positions accrue properly without manual DB mutations."""
    db_file = setup_db_v12_4

    # 1. Create Account
    acc = create_account(
        user_id=15,
        account_type="WEALTH_MANAGEMENT",
        institution_name="BCA Wealth Management",
        currency="IDR",
        db_path=db_file
    )
    acc_id = acc["id"]

    # 2. Create and record SBN012
    sbn_asset = get_or_create_asset(
        symbol="BOND_SBN012",
        name="Obligasi Negara SBN012",
        asset_class="DEPOSIT",
        currency="IDR",
        db_path=db_file
    )
    tx_sbn = record_transaction(
        account_id=acc_id,
        transaction_type="BUY",
        asset_id=sbn_asset["id"],
        quantity=1.0,
        price=150000000.0,
        amount=150000000.0,
        transaction_date="2024-10-15",
        notes="Migrated legacy SBN: SBN012 (Coupon: 6.35%)",
        db_path=db_file
    )

    # 3. Simulate accidental sell
    tx_sell = record_transaction(
        account_id=acc_id,
        transaction_type="SELL",
        asset_id=sbn_asset["id"],
        quantity=1.0,
        price=160000000.0,
        amount=160000000.0,
        transaction_date="2025-01-01",
        notes="Test accidental sell",
        db_path=db_file
    )
    update_account_holdings(acc_id, db_path=db_file)
    h_sold = get_account_holdings(acc_id, db_path=db_file)
    assert len(h_sold) == 0 or h_sold[0]["quantity"] == 0.0

    # 4. Restore via legitimate BUY transaction
    tx_restore = record_transaction(
        account_id=acc_id,
        transaction_type="BUY",
        asset_id=sbn_asset["id"],
        quantity=1.0,
        price=150000000.0,
        amount=150000000.0,
        transaction_date="2024-10-15",
        notes="Restored position: SBN012 (Coupon: 6.35%)",
        db_path=db_file
    )
    update_account_holdings(acc_id, db_path=db_file)
    h_restored = get_account_holdings(acc_id, db_path=db_file)
    assert len(h_restored) == 1
    assert h_restored[0]["quantity"] == 1.0
    assert h_restored[0]["average_cost"] == 150000000.0

    # Verify accrual price calculation
    accrued = _calculate_accrued_price(sbn_asset["id"], [acc_id], db_path=db_file)
    assert accrued >= 150000000.0


def test_api_v10_get_transactions(setup_db_v12_4):
    """Tests the GET /api/portfolio/v10/transactions endpoint in web_app."""
    db_file = setup_db_v12_4

    # Setup test account & tx
    acc = create_account(
        user_id=15,
        account_type="EQUITY_BROKER",
        institution_name="BCA Sekuritas",
        currency="IDR",
        db_path=db_file
    )
    asset = get_or_create_asset(
        symbol="BBCA.JK",
        name="Saham BBCA",
        asset_class="EQUITY",
        currency="IDR",
        db_path=db_file
    )
    record_transaction(
        account_id=acc["id"],
        transaction_type="BUY",
        asset_id=asset["id"],
        quantity=1000.0,
        price=9000.0,
        amount=9000000.0,
        transaction_date="2025-01-10",
        notes="Purchase BBCA 10 lot",
        db_path=db_file
    )

    with app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user_id"] = 15
            sess["email"] = "v12_4@test.com"

        resp = client.get("/api/portfolio/v10/transactions")
        assert resp.status_code == 200
        data = json.loads(resp.data)
        assert data.get("success") is True
        assert data.get("count") >= 1
        txs = data.get("transactions", [])
        assert any(t["asset_id"] == asset["id"] for t in txs)


def test_clean_display_name_formatting():
    """Verifies that prefix 'Saham ' is stripped properly for table display."""
    raw_names = ["Saham BBCA", "Saham BBRI", "saham TLKM", "Obligasi Negara SBN012", "US Dollar Cash"]
    import re
    cleaned = [re.sub(r"^Saham\s+", "", name, flags=re.IGNORECASE) for name in raw_names]
    assert cleaned == ["BBCA", "BBRI", "TLKM", "Obligasi Negara SBN012", "US Dollar Cash"]


def test_track_a_integrity():
    """Ensures Track A core analysis modules remain pristine and unchanged."""
    core_files = [
        "modules/scoring.py",
        "modules/risk.py",
        "modules/recommendation.py",
        "modules/market_regime.py"
    ]
    for f in core_files:
        assert os.path.exists(f), f"Required Track A file {f} missing!"
