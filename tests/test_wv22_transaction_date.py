"""
Unit and Integration Tests for W-V22: transaction_date persistence and TWR/XIRR accuracy.
File: tests/test_wv22_transaction_date.py
"""

import os
import datetime
import pytest
from web_app import app
from database.db import init_portfolio_db, get_db_connection
import database.db as db_mod
import modules.auth as auth
from modules.portfolio_core.account import create_account
from modules.portfolio_core.asset import get_or_create_asset, update_asset_price


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Fixture providing an isolated test database and configured Flask test client."""
    db_file = str(tmp_path / "test_wv22_users.db")
    monkeypatch.setattr(db_mod, "DB_PATH", db_file)
    monkeypatch.setattr(auth, "DB_PATH", db_file)
    monkeypatch.setattr(auth, "DB_DIR", str(tmp_path))
    
    init_portfolio_db(db_path=db_file)
    auth.init_db()

    app.config["TESTING"] = True
    app.config["SECRET_KEY"] = "wv22-test-secret-key"

    with app.test_client() as test_client:
        yield test_client, db_file


def _login_user(client, email="wv22_user@example.com", password="Password123!", full_name="User W-V22"):
    """Helper to create and log in a test user."""
    auth.register_user(email, password, full_name)
    user, err = auth.authenticate_user(email, password)
    assert err is None
    with client.session_transaction() as sess:
        sess["user_id"] = user["id"]
        sess["user_email"] = user["email"]
        sess["user_name"] = user["full_name"]
        sess["user_role"] = user["role"]
    return user


def test_transaction_date_persisted_custom(client):
    """Test that custom transaction_date is correctly extracted, stored, and returned."""
    c, db_file = client
    user = _login_user(c, email="custom_date@test.com")

    # 1. Create account
    acc = create_account(user["id"], "EQUITY_BROKER", "Mandiri Sekuritas", db_path=db_file)

    # 2. Add BUY transaction with custom date in 2024
    payload = {
        "account_id": acc["id"],
        "transaction_type": "BUY",
        "symbol": "BBCA.JK",
        "asset_class": "EQUITY",
        "quantity": 1000.0,
        "price": 9500.0,
        "amount": 9500000.0,
        "transaction_date": "2024-05-15",
        "notes": "Historical buy"
    }
    resp = c.post("/api/portfolio/v10/transactions/add", json=payload)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert data["transaction"]["transaction_date"].startswith("2024-05-15")

    # 3. Retrieve transactions via GET endpoint
    get_resp = c.get("/api/portfolio/v10/transactions")
    assert get_resp.status_code == 200
    get_data = get_resp.get_json()
    assert get_data["success"] is True
    assert len(get_data["transactions"]) == 1
    stored_tx = get_data["transactions"][0]
    assert stored_tx["transaction_date"].startswith("2024-05-15")


def test_transaction_date_default_when_omitted(client):
    """Test that omitting transaction_date defaults to current timestamp."""
    c, db_file = client
    user = _login_user(c, email="default_date@test.com")
    acc = create_account(user["id"], "EQUITY_BROKER", "BCA Sekuritas", db_path=db_file)

    payload = {
        "account_id": acc["id"],
        "transaction_type": "DEPOSIT",
        "amount": 50000000.0,
        "quantity": 1.0,
        "price": 50000000.0
    }
    resp = c.post("/api/portfolio/v10/transactions/add", json=payload)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    # Today's date prefix (support both local date and SQLite CURRENT_TIMESTAMP UTC date)
    today_local = datetime.date.today().isoformat()
    today_utc = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    tx_date = data["transaction"]["transaction_date"]
    assert tx_date.startswith(today_local) or tx_date.startswith(today_utc)


def test_transaction_date_invalid_formats_rejected(client):
    """Test that invalid date strings return 400 Bad Request."""
    c, db_file = client
    user = _login_user(c, email="invalid_date@test.com")
    acc = create_account(user["id"], "EQUITY_BROKER", "BCA Sekuritas", db_path=db_file)

    invalid_dates = [
        "not-a-date",
        "2025/01/01",
        "01-01-2025",
        "2025-02-31",      # Invalid calendar date
        "2025-13-01",      # Invalid month
        "2025-01",         # Too short
        "2025-01-01XYZ"    # Invalid delimiter
    ]

    for inv in invalid_dates:
        payload = {
            "account_id": acc["id"],
            "transaction_type": "DEPOSIT",
            "amount": 10000000.0,
            "quantity": 1.0,
            "price": 10000000.0,
            "transaction_date": inv
        }
        resp = c.post("/api/portfolio/v10/transactions/add", json=payload)
        assert resp.status_code == 400, f"Expected 400 for date: {inv}, got {resp.status_code}"
        data = resp.get_json()
        assert "Format transaction_date tidak valid" in data.get("error", "")


def test_transaction_date_future_date_rejected(client):
    """Test that future dates are rejected with 400 Bad Request."""
    c, db_file = client
    user = _login_user(c, email="future_date@test.com")
    acc = create_account(user["id"], "EQUITY_BROKER", "BCA Sekuritas", db_path=db_file)

    future_date = (datetime.date.today() + datetime.timedelta(days=10)).isoformat()
    payload = {
        "account_id": acc["id"],
        "transaction_type": "DEPOSIT",
        "amount": 10000000.0,
        "quantity": 1.0,
        "price": 10000000.0,
        "transaction_date": future_date
    }
    resp = c.post("/api/portfolio/v10/transactions/add", json=payload)
    assert resp.status_code == 400
    data = resp.get_json()
    assert "tidak boleh di masa depan" in data.get("error", "")


def test_backdated_deposit_affects_xirr_accurately(client):
    """
    Test mathematical effect on XIRR:
    - Deposit Rp 100M backdated to 2024-01-01 (~2.65 years ago).
    - Buy asset on 2024-01-01 and appreciate asset price to Rp 12,000.
    - Total portfolio value becomes Rp 220M (+120% overall return).
    - Over ~2.65 years, annualized XIRR is ~34.5%, which is mathematically far lower
      than 120.0% simple flat return (avoiding day 0 fallback).
    """
    c, db_file = client
    user = _login_user(c, email="xirr_test@test.com")
    acc = create_account(user["id"], "EQUITY_BROKER", "BCA Sekuritas", db_path=db_file)

    # 1. Backdated deposit of Rp 100M on 2024-01-01
    dep_payload = {
        "account_id": acc["id"],
        "transaction_type": "DEPOSIT",
        "amount": 100000000.0,
        "quantity": 1.0,
        "price": 100000000.0,
        "transaction_date": "2024-01-01"
    }
    dep_resp = c.post("/api/portfolio/v10/transactions/add", json=dep_payload)
    assert dep_resp.status_code == 200

    # 2. Buy asset on 2024-01-01
    buy_payload = {
        "account_id": acc["id"],
        "transaction_type": "BUY",
        "symbol": "BBCA.JK",
        "asset_class": "EQUITY",
        "quantity": 10000.0,
        "price": 10000.0,
        "amount": 100000000.0,
        "transaction_date": "2024-01-01"
    }
    buy_resp = c.post("/api/portfolio/v10/transactions/add", json=buy_payload)
    assert buy_resp.status_code == 200

    # 3. Simulate asset price appreciation to Rp 12,000 (stock holding value = Rp 120M)
    asset_id = buy_resp.get_json()["transaction"]["asset_id"]
    update_asset_price(asset_id, 12000.0, db_path=db_file)

    # 4. Fetch returns metrics
    ret_resp = c.get("/api/portfolio/v10/returns")
    assert ret_resp.status_code == 200
    ret_data = ret_resp.get_json()
    assert ret_data["success"] is True
    metrics = ret_data["metrics"]

    assert metrics["has_valid_metrics"] is True
    xirr = metrics["xirr_pct"]
    assert 30.0 < xirr < 40.0, f"Expected annualized XIRR between 30% and 40%, got {xirr}%"
    assert xirr < 120.0, f"Expected annualized XIRR < simple return 120%, got {xirr}%"
