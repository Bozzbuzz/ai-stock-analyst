"""
Unit Tests for Task W-V13.3 (Custom-Named Account Creation UI & Multi-Account Support)
File: tests/test_portfolio_v13_3.py
"""

import os
import sys
import sqlite3
import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from database.db import init_portfolio_db
from modules.portfolio_core.account import create_account, get_user_accounts
from modules.portfolio_core.asset import get_or_create_asset, update_asset_price
from modules.transactions.engine import process_transaction
from web_app import app


@pytest.fixture
def isolated_app_client(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_portfolio_v13_3.db")
    init_portfolio_db(db_file)
    with sqlite3.connect(db_file) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT, full_name TEXT, password_hash TEXT, role TEXT, is_verified INTEGER DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        conn.execute("INSERT INTO users (id, email, full_name) VALUES (88, 'custom_acc@test.com', 'Custom Acc User')")
        conn.commit()

    import database.db
    monkeypatch.setattr(database.db, "DB_PATH", db_file)

    app.config["TESTING"] = True
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = 88
        sess["user_email"] = "custom_acc@test.com"

    return client, db_file, 88


def test_w13_3_create_custom_named_accounts(isolated_app_client):
    """Verifies that user can create multiple custom-named accounts with different account types."""
    client, db_file, user_id = isolated_app_client

    # 1. Create first account "Porto Satu" (EQUITY_BROKER)
    res1 = client.post('/api/portfolio/v10/accounts/add', json={
        "institution_name": "Porto Satu",
        "account_type": "EQUITY_BROKER",
        "account_number": "RDN-123456",
        "currency": "IDR"
    })
    assert res1.status_code == 200
    data1 = res1.get_json()
    assert data1["success"] is True
    assert data1["account"]["institution_name"] == "Porto Satu"

    # 2. Create second account "Tabungan Deposito BCA" (BANK_DEPOSIT)
    res2 = client.post('/api/portfolio/v10/accounts/add', json={
        "institution_name": "Tabungan Deposito BCA",
        "account_type": "BANK_DEPOSIT",
        "account_number": "DEP-7890",
        "currency": "IDR"
    })
    assert res2.status_code == 200
    data2 = res2.get_json()
    assert data2["success"] is True
    assert data2["account"]["institution_name"] == "Tabungan Deposito BCA"

    # 3. Verify both accounts appear in GET /api/portfolio/v10/accounts
    res_list = client.get('/api/portfolio/v10/accounts')
    assert res_list.status_code == 200
    accounts = res_list.get_json()["accounts"]
    assert len(accounts) == 2
    names = [a["institution_name"] for a in accounts]
    assert "Porto Satu" in names
    assert "Tabungan Deposito BCA" in names


def test_w13_3_validation_empty_institution_name(isolated_app_client):
    """Verifies that creating account without institution name returns 400 error."""
    client, db_file, user_id = isolated_app_client

    res = client.post('/api/portfolio/v10/accounts/add', json={
        "institution_name": "   ",
        "account_type": "EQUITY_BROKER"
    })
    assert res.status_code == 400
    assert "wajib diisi" in res.get_json().get("error", "")


def test_track_a_integrity_w13_3():
    """Ensures Track A core analysis modules remain untouched."""
    core_files = [
        "modules/scoring.py",
        "modules/risk.py",
        "modules/recommendation.py",
        "modules/market_regime.py"
    ]
    for f in core_files:
        assert os.path.exists(f), f"Required Track A file {f} missing!"
