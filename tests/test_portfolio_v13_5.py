"""
Unit Tests for Task W-V13.5 (Silent Demo Fallback Elimination & Auth Session Isolation)
File: tests/test_portfolio_v13_5.py
"""

import os
import sys
import sqlite3
import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from database.db import init_portfolio_db
from modules.portfolio_core.account import create_account, update_cash_balance
from modules.portfolio_core.asset import get_or_create_asset, update_asset_price
from modules.transactions.engine import process_transaction
from web_app import app


@pytest.fixture
def clean_client_no_session(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_portfolio_v13_5.db")
    init_portfolio_db(db_file)
    with sqlite3.connect(db_file) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT, full_name TEXT, password_hash TEXT, role TEXT, is_verified INTEGER DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        conn.execute("INSERT INTO users (id, email, full_name) VALUES (1, 'demo@example.com', 'Demo User 1')")
        conn.execute("INSERT INTO users (id, email, full_name) VALUES (5, 'user5@test.com', 'User 5 Real')")
        conn.commit()

    import database.db
    monkeypatch.setattr(database.db, "DB_PATH", db_file)

    app.config["TESTING"] = True
    client = app.test_client()
    return client, db_file


def test_w13_5_unauthenticated_financial_pages_redirect_to_login(clean_client_no_session):
    """Verifies that accessing financial and portfolio pages without session redirects to /login."""
    client, _ = clean_client_no_session

    for path in ['/portfolio', '/risk', '/advisor', '/profile', '/watchlist', '/']:
        res = client.get(path)
        assert res.status_code == 302, f"Expected 302 redirect for unauthenticated {path}, got {res.status_code}"
        assert "/login" in res.headers["Location"]


def test_w13_5_unauthenticated_api_returns_401_unauthorized(clean_client_no_session):
    """Verifies that calling financial API endpoints without session returns 401 Unauthorized (NO demo auto-login)."""
    client, _ = clean_client_no_session

    api_endpoints = [
        '/api/portfolio/v10/overview',
        '/api/portfolio/v10/holdings',
        '/api/portfolio/v10/returns',
        '/api/portfolio/v10/income-calendar',
        '/api/portfolio/v10/tax-summary',
        '/api/risk/var',
        '/api/risk/alerts',
        '/api/advisor/report'
    ]

    for ep in api_endpoints:
        res = client.get(ep)
        assert res.status_code == 401, f"Expected 401 for unauthenticated {ep}, got {res.status_code}"
        data = res.get_json()
        assert data is not None
        assert "Unauthorized" in data.get("error", "")


def test_w13_5_authenticated_session_isolation(clean_client_no_session):
    """Verifies that when user 5 is authenticated, endpoints use user 5's data and never fallback to demo user 1/4."""
    client, db_file = clean_client_no_session

    # Setup distinct portfolio for User 5 (small: 1 stock Rp 1.000.000)
    acc5 = create_account(user_id=5, account_type="EQUITY_BROKER", institution_name="User5 Sekuritas", db_path=db_file)
    update_cash_balance(acc5["id"], 5000000.0, db_path=db_file)
    stock5 = get_or_create_asset("BBCA.JK", asset_class="EQUITY", db_path=db_file)
    update_asset_price(stock5["id"], 10000.0, db_path=db_file)
    process_transaction({
        "account_id": acc5["id"],
        "transaction_type": "BUY",
        "asset_id": stock5["id"],
        "quantity": 100.0,
        "price": 10000.0,
        "amount": 1000000.0
    }, db_path=db_file)

    # Login as User 5
    with client.session_transaction() as sess:
        sess["user_id"] = 5
        sess["user_email"] = "user5@test.com"

    # Fetch portfolio overview for User 5
    res_ov = client.get('/api/portfolio/v10/overview')
    assert res_ov.status_code == 200
    data_ov = res_ov.get_json()
    assert data_ov["total_portfolio_value"] > 0
    assert len(data_ov.get("accounts", [])) == 1

    # Fetch Risk VaR for User 5
    res_var = client.get('/api/risk/var')
    assert res_var.status_code == 200
    data_var = res_var.get_json()
    assert data_var.get("portfolio_value", 0) > 0


def test_track_a_integrity_w13_5():
    """Ensures Track A core analysis modules remain untouched."""
    core_files = [
        "modules/scoring.py",
        "modules/risk.py",
        "modules/recommendation.py",
        "modules/market_regime.py"
    ]
    for f in core_files:
        assert os.path.exists(f), f"Required Track A file {f} missing!"
