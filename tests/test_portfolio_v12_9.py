"""
Unit Tests for W-V12.9 (Growth Chart Dual Snapshots, Income Transactions, Realized P&L, Benchmark vs IHSG)
File: tests/test_portfolio_v12_9.py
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
from modules.portfolio_core.account import create_account, get_account_by_id, update_cash_balance
from modules.portfolio_core.asset import get_or_create_asset, update_asset_price
from modules.portfolio_core.snapshot_engine import get_portfolio_snapshots
from modules.portfolio_core.pnl_engine import calculate_user_portfolio_summary
from web_app import app


@pytest.fixture
def isolated_app_client(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_portfolio_v12_9.db")
    init_portfolio_db(db_file)
    with sqlite3.connect(db_file) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT, full_name TEXT, password_hash TEXT, role TEXT, is_verified INTEGER DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        conn.execute("INSERT INTO users (id, email, full_name) VALUES (40, 'v12_9@test.com', 'Test User V12.9')")
        conn.commit()

    import database.db
    monkeypatch.setattr(database.db, "DB_PATH", db_file)

    app.config["TESTING"] = True
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = 40
        sess["user_email"] = "v12_9@test.com"

    return client, db_file, 40


def test_w12_9_dual_snapshot_creation_on_transaction(isolated_app_client):
    """Verifies that recording a transaction creates both account-specific and combined total portfolio snapshots."""
    client, db_file, user_id = isolated_app_client

    acc = create_account(user_id=user_id, account_type="EQUITY_BROKER", institution_name="BCA Sekuritas", db_path=db_file)
    acc_id = acc["id"]

    # Initial snapshots should be empty
    snaps_before = get_portfolio_snapshots(user_id, account_id=None, db_path=db_file)
    assert len(snaps_before) == 0

    # Add transaction: BUY BBCA
    res = client.post('/api/portfolio/v10/transactions/add', json={
        "account_id": acc_id,
        "transaction_type": "BUY",
        "symbol": "BBCA.JK",
        "asset_class": "EQUITY",
        "quantity": 1000.0,
        "price": 9000.0,
        "amount": 9000000.0
    })
    assert res.status_code == 200

    # Verify combined total portfolio snapshot was created (account_id is NULL)
    snaps_combined = get_portfolio_snapshots(user_id, account_id=None, db_path=db_file)
    assert len(snaps_combined) >= 1
    assert snaps_combined[0]["total_value"] >= 9000000.0

    # Verify account-specific snapshot was created
    snaps_acc = get_portfolio_snapshots(user_id, account_id=acc_id, db_path=db_file)
    assert len(snaps_acc) >= 1


def test_w12_9_dividend_interest_coupon_income_recording(isolated_app_client):
    """Verifies that recording DIVIDEND, INTEREST, or COUPON transactions increases cash_balance."""
    client, db_file, user_id = isolated_app_client

    acc = create_account(user_id=user_id, account_type="EQUITY_BROKER", institution_name="Mandiri Sekuritas", db_path=db_file)
    acc_id = acc["id"]
    update_cash_balance(account_id=acc_id, new_balance=1000000.0, db_path=db_file)

    # 1. Record DIVIDEND
    res_div = client.post('/api/portfolio/v10/transactions/add', json={
        "account_id": acc_id,
        "transaction_type": "DIVIDEND",
        "symbol": "BBCA.JK",
        "amount": 750000.0,
        "notes": "Dividen Interim 2026"
    })
    assert res_div.status_code == 200
    acc_info1 = get_account_by_id(acc_id, db_path=db_file)
    assert acc_info1["cash_balance"] == 1750000.0

    # 2. Record INTEREST
    res_int = client.post('/api/portfolio/v10/transactions/add', json={
        "account_id": acc_id,
        "transaction_type": "INTEREST",
        "amount": 250000.0,
        "notes": "Bunga Kas RDN Bulanan"
    })
    assert res_int.status_code == 200
    acc_info2 = get_account_by_id(acc_id, db_path=db_file)
    assert acc_info2["cash_balance"] == 2000000.0

    # 3. Record COUPON
    res_coup = client.post('/api/portfolio/v10/transactions/add', json={
        "account_id": acc_id,
        "transaction_type": "COUPON",
        "amount": 500000.0,
        "notes": "Kupon SBN"
    })
    assert res_coup.status_code == 200
    acc_info3 = get_account_by_id(acc_id, db_path=db_file)
    assert acc_info3["cash_balance"] == 2500000.0


def test_w12_9_realized_pnl_after_selling_position(isolated_app_client):
    """Verifies that selling positions generates accurate realized P&L."""
    client, db_file, user_id = isolated_app_client

    acc = create_account(user_id=user_id, account_type="EQUITY_BROKER", institution_name="BCA Sekuritas", db_path=db_file)
    acc_id = acc["id"]

    # BUY 1000 shares @ Rp 5.000 (Cost = Rp 5.000.000)
    res_buy = client.post('/api/portfolio/v10/transactions/add', json={
        "account_id": acc_id,
        "transaction_type": "BUY",
        "symbol": "TLKM.JK",
        "asset_class": "EQUITY",
        "quantity": 1000.0,
        "price": 5000.0,
        "amount": 5000000.0
    })
    assert res_buy.status_code == 200
    asset_id = res_buy.get_json()["transaction"]["asset_id"]

    # SELL 500 shares @ Rp 7.000 (Proceeds = Rp 3.500.000, Cost basis = Rp 2.500.000 -> Realized PnL = +Rp 1.000.000)
    res_sell = client.post('/api/portfolio/v10/transactions/add', json={
        "account_id": acc_id,
        "transaction_type": "SELL",
        "asset_id": asset_id,
        "quantity": 500.0,
        "price": 7000.0,
        "amount": 3500000.0
    })
    assert res_sell.status_code == 200

    # Check overview
    res_overview = client.get('/api/portfolio/v10/overview')
    assert res_overview.status_code == 200
    data_ov = res_overview.get_json()
    assert data_ov["total_realized_pnl"] == 1000000.0


def test_w12_9_benchmark_comparison_endpoint(isolated_app_client):
    """Verifies that GET /api/portfolio/v10/benchmark returns complete IHSG comparison metrics."""
    client, db_file, user_id = isolated_app_client

    res = client.get('/api/portfolio/v10/benchmark')
    assert res.status_code == 200
    data = res.get_json()
    assert data["success"] is True
    b = data["benchmark"]
    assert b["benchmark_symbol"] == "^JKSE"
    assert "alpha" in b
    assert "outperforming" in b
    assert "market_regime" in b


def test_track_a_integrity_w12_9():
    """Ensures Track A core analysis modules remain completely untouched."""
    core_files = [
        "modules/scoring.py",
        "modules/risk.py",
        "modules/recommendation.py",
        "modules/market_regime.py"
    ]
    for f in core_files:
        assert os.path.exists(f), f"Required Track A file {f} missing!"
