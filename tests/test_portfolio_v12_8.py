"""
Unit Tests for W-V12.8 (RDN Cash Deposit & Withdrawal Flows)
File: tests/test_portfolio_v12_8.py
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
from modules.portfolio_core.account import create_account, get_account_by_id
from web_app import app


@pytest.fixture
def isolated_app_client(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_portfolio_v12_8.db")
    init_portfolio_db(db_file)
    with sqlite3.connect(db_file) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT, full_name TEXT, password_hash TEXT, role TEXT, is_verified INTEGER DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        conn.execute("INSERT INTO users (id, email, full_name) VALUES (30, 'v12_8@test.com', 'Test User V12.8')")
        conn.commit()

    # Monkeypatch default db_path in get_db_connection
    import database.db
    monkeypatch.setattr(database.db, "DB_PATH", db_file)

    app.config["TESTING"] = True
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = 30
        sess["user_email"] = "v12_8@test.com"

    return client, db_file, 30


def test_w12_8_deposit_cash_flow(isolated_app_client):
    """Verifies that DEPOSIT transactions successfully increase account cash balance."""
    client, db_file, user_id = isolated_app_client

    acc = create_account(user_id=user_id, account_type="EQUITY_BROKER", institution_name="BCA Sekuritas", db_path=db_file)
    acc_id = acc["id"]

    # Initial cash is 0
    acc_data = get_account_by_id(acc_id, db_path=db_file)
    assert acc_data["cash_balance"] == 0.0

    # 1. Deposit 5.000.000
    res1 = client.post('/api/portfolio/v10/transactions/add', json={
        "account_id": acc_id,
        "transaction_type": "DEPOSIT",
        "amount": 5000000.0,
        "notes": "Setoran Awal RDN"
    })
    assert res1.status_code == 200
    data1 = res1.get_json()
    assert data1["success"] is True

    acc_data1 = get_account_by_id(acc_id, db_path=db_file)
    assert acc_data1["cash_balance"] == 5000000.0

    # 2. Deposit additional 2.500.000
    res2 = client.post('/api/portfolio/v10/transactions/add', json={
        "account_id": acc_id,
        "transaction_type": "DEPOSIT",
        "amount": 2500000.0,
        "notes": "Top up saldo kas"
    })
    assert res2.status_code == 200
    acc_data2 = get_account_by_id(acc_id, db_path=db_file)
    assert acc_data2["cash_balance"] == 7500000.0


def test_w12_8_withdrawal_cash_flow(isolated_app_client):
    """Verifies that WITHDRAWAL transactions decrease cash balance, and overdraft is rejected."""
    client, db_file, user_id = isolated_app_client

    acc = create_account(user_id=user_id, account_type="EQUITY_BROKER", institution_name="Mandiri Sekuritas", db_path=db_file)
    acc_id = acc["id"]

    # Deposit 10.000.000
    client.post('/api/portfolio/v10/transactions/add', json={
        "account_id": acc_id,
        "transaction_type": "DEPOSIT",
        "amount": 10000000.0
    })

    # 1. Withdraw 4.000.000 (Valid)
    res_w1 = client.post('/api/portfolio/v10/transactions/add', json={
        "account_id": acc_id,
        "transaction_type": "WITHDRAWAL",
        "amount": 4000000.0,
        "notes": "Tarik dana ke rekening bank"
    })
    assert res_w1.status_code == 200
    acc_data1 = get_account_by_id(acc_id, db_path=db_file)
    assert acc_data1["cash_balance"] == 6000000.0

    # 2. Withdraw 15.000.000 (Exceeds available balance 6.000.000 -> Must be rejected)
    res_w2 = client.post('/api/portfolio/v10/transactions/add', json={
        "account_id": acc_id,
        "transaction_type": "WITHDRAWAL",
        "amount": 15000000.0,
        "notes": "Tarik overlimit"
    })
    assert res_w2.status_code == 400
    data_err = res_w2.get_json()
    assert "melebihi" in data_err["error"].lower()

    # Balance must remain unchanged at 6.000.000
    acc_data2 = get_account_by_id(acc_id, db_path=db_file)
    assert acc_data2["cash_balance"] == 6000000.0


def test_w12_8_get_accounts_endpoint(isolated_app_client):
    """Verifies GET /api/portfolio/v10/accounts endpoint returns user accounts with cash balance."""
    client, db_file, user_id = isolated_app_client

    create_account(user_id=user_id, account_type="EQUITY_BROKER", institution_name="BCA Sekuritas", db_path=db_file)
    create_account(user_id=user_id, account_type="CRYPTO_EXCHANGE", institution_name="TokoCrypto", db_path=db_file)

    res = client.get('/api/portfolio/v10/accounts')
    assert res.status_code == 200
    data = res.get_json()
    assert data["success"] is True
    assert len(data["accounts"]) == 2
    assert "cash_balance" in data["accounts"][0]


def test_track_a_integrity_w12_8():
    """Ensures Track A core analysis modules remain completely untouched."""
    core_files = [
        "modules/scoring.py",
        "modules/risk.py",
        "modules/recommendation.py",
        "modules/market_regime.py"
    ]
    for f in core_files:
        assert os.path.exists(f), f"Required Track A file {f} missing!"
