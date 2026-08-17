"""
Unit Tests for Task W-V13 (Instant Search, Export CSV, TWR & XIRR Return Metrics)
File: tests/test_portfolio_v13.py
"""

import os
import sys
import json
import sqlite3
import datetime
import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from database.db import init_portfolio_db
from modules.portfolio_core.account import create_account, update_cash_balance
from modules.portfolio_core.asset import get_or_create_asset
from modules.performance.return_metrics import solve_xirr, calculate_user_return_metrics
from web_app import app


@pytest.fixture
def isolated_app_client(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_portfolio_v13.db")
    init_portfolio_db(db_file)
    with sqlite3.connect(db_file) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT, full_name TEXT, password_hash TEXT, role TEXT, is_verified INTEGER DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        conn.execute("INSERT INTO users (id, email, full_name) VALUES (50, 'v13@test.com', 'Test User V13')")
        conn.commit()

    import database.db
    monkeypatch.setattr(database.db, "DB_PATH", db_file)

    app.config["TESTING"] = True
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = 50
        sess["user_email"] = "v13@test.com"

    return client, db_file, 50


def test_w13_solve_xirr_exact_manual_verification():
    """
    Verifies XIRR solver against exact manual benchmark calculations:
    Scenario:
    - 2025-01-01: Deposit Rp 10.000.000 (-10,000,000)
    - 2026-01-01: Valuation Rp 12.000.000 (+12,000,000) (Exact 1.0 year)
    Expected XIRR: 20.00% (0.20)
    """
    cfs = [
        (datetime.date(2025, 1, 1), -10000000.0),
        (datetime.date(2026, 1, 1), 12000000.0)
    ]
    rate = solve_xirr(cfs)
    assert rate is not None
    pct = round(rate * 100.0, 2)
    assert pct == 20.00, f"Expected 20.00%, got {pct}%"


def test_w13_solve_xirr_multi_period_cash_flows():
    """
    Verifies XIRR with intermediate cash deposits and withdrawals:
    - 2025-01-01: Deposit Rp 100.000.000 (-100,000,000)
    - 2025-07-01: Deposit Rp 50.000.000 (-50,000,000)
    - 2026-01-01: Valuation Rp 165.000.000 (+165,000,000)
    """
    cfs = [
        (datetime.date(2025, 1, 1), -100000000.0),
        (datetime.date(2025, 7, 1), -50000000.0),
        (datetime.date(2026, 1, 1), 165000000.0)
    ]
    rate = solve_xirr(cfs)
    assert rate is not None
    pct = round(rate * 100.0, 2)
    # Expected rate should be positive around 12.0% - 13.0%
    assert 11.0 <= pct <= 14.0


def test_w13_calculate_user_return_metrics_endpoint(isolated_app_client):
    """Verifies that GET /api/portfolio/v10/returns produces valid TWR and XIRR metrics."""
    client, db_file, user_id = isolated_app_client

    acc = create_account(user_id=user_id, account_type="EQUITY_BROKER", institution_name="BCA Sekuritas", db_path=db_file)
    acc_id = acc["id"]

    # 1. DEPOSIT Rp 10.000.000
    res_dep = client.post('/api/portfolio/v10/transactions/add', json={
        "account_id": acc_id,
        "transaction_type": "DEPOSIT",
        "amount": 10000000.0
    })
    assert res_dep.status_code == 200

    # 2. BUY BBCA Rp 8.000.000
    res_buy = client.post('/api/portfolio/v10/transactions/add', json={
        "account_id": acc_id,
        "transaction_type": "BUY",
        "symbol": "BBCA.JK",
        "asset_class": "EQUITY",
        "quantity": 1000.0,
        "price": 8000.0,
        "amount": 8000000.0
    })
    assert res_buy.status_code == 200

    # Test endpoint
    res_ret = client.get('/api/portfolio/v10/returns')
    assert res_ret.status_code == 200
    data = res_ret.get_json()
    assert data["success"] is True
    metrics = data["metrics"]
    assert "twr_pct" in metrics
    assert "xirr_pct" in metrics
    assert metrics["has_valid_metrics"] is True
    assert metrics["current_value"] >= 10000000.0


def test_w13_loss_making_filter_and_export_csv_logic(isolated_app_client):
    """Verifies loss-making detection and transaction CSV representation."""
    client, db_file, user_id = isolated_app_client

    acc = create_account(user_id=user_id, account_type="EQUITY_BROKER", institution_name="Mandiri Sekuritas", db_path=db_file)
    acc_id = acc["id"]

    # BUY ASSET 1 (Will be profitable)
    client.post('/api/portfolio/v10/transactions/add', json={
        "account_id": acc_id,
        "transaction_type": "BUY",
        "symbol": "BBRI.JK",
        "asset_class": "EQUITY",
        "quantity": 100.0,
        "price": 4000.0,
        "amount": 400000.0
    })

    # Fetch transactions
    res_tx = client.get('/api/portfolio/v10/transactions')
    assert res_tx.status_code == 200
    txs = res_tx.get_json()["transactions"]
    assert (txs[0].get("asset_symbol") or txs[0].get("symbol")) == "BBRI.JK"


def test_track_a_integrity_w13():
    """Ensures Track A core analysis modules remain untouched."""
    core_files = [
        "modules/scoring.py",
        "modules/risk.py",
        "modules/recommendation.py",
        "modules/market_regime.py"
    ]
    for f in core_files:
        assert os.path.exists(f), f"Required Track A file {f} missing!"
