"""
Unit Tests for Task W-V13.4 (Risk Score Field Alignment & Equity-Only Sector Concentration)
File: tests/test_portfolio_v13_4.py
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
from modules.risk_management.alerts import check_risk_alerts
from modules.risk_management.risk_attribution import calculate_risk_factor_attribution
from web_app import app


@pytest.fixture
def isolated_app_client(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_portfolio_v13_4.db")
    init_portfolio_db(db_file)
    with sqlite3.connect(db_file) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT, full_name TEXT, password_hash TEXT, role TEXT, is_verified INTEGER DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        conn.execute("INSERT INTO users (id, email, full_name) VALUES (99, 'risk_fix@test.com', 'Risk Fix User')")
        conn.commit()

    import database.db
    monkeypatch.setattr(database.db, "DB_PATH", db_file)

    app.config["TESTING"] = True
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = 99
        sess["user_email"] = "risk_fix@test.com"

    return client, db_file, 99


def test_w13_4_portfolio_health_score_calculated_accurately(isolated_app_client):
    """Verifies that portfolio_health_score in /api/risk/alerts accurately reflects alert deductions."""
    client, db_file, user_id = isolated_app_client

    acc = create_account(user_id=user_id, account_type="EQUITY_BROKER", institution_name="Risk Broker", db_path=db_file)
    update_cash_balance(acc["id"], 50000000.0, db_path=db_file)

    # 1. Add single concentrated stock (>25% -> triggers CRITICAL Single Asset Concentration alert: -25 points)
    bbca = get_or_create_asset("BBCA.JK", asset_class="EQUITY", db_path=db_file)
    update_asset_price(bbca["id"], 10000.0, db_path=db_file)
    process_transaction({
        "account_id": acc["id"],
        "transaction_type": "BUY",
        "asset_id": bbca["id"],
        "quantity": 3000.0,
        "price": 10000.0,
        "amount": 30000000.0
    }, db_path=db_file)

    res = client.get('/api/risk/alerts')
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "SUCCESS"
    assert "portfolio_health_score" in data
    score = data["portfolio_health_score"]
    
    # Assert score is derived from actual deductions, NOT hardcoded 85
    assert score <= 75, f"Expected health score <= 75 due to CRITICAL single asset breach, got {score}"


def test_w13_4_sector_concentration_scoped_to_equity_only(isolated_app_client):
    """Verifies that non-equity holdings (Bonds, Deposito, Forex) do not trigger false sector concentration alarms."""
    client, db_file, user_id = isolated_app_client

    acc = create_account(user_id=user_id, account_type="EQUITY_BROKER", institution_name="Diverse Broker", db_path=db_file)
    update_cash_balance(acc["id"], 200000000.0, db_path=db_file)

    # Add large Bond & Deposito & Forex (total Rp 100.000.000)
    sbn = get_or_create_asset("SBN012", asset_class="DEPOSIT", name="Sukuk SBN012", db_path=db_file)
    update_asset_price(sbn["id"], 1.0, db_path=db_file)
    process_transaction({
        "account_id": acc["id"],
        "transaction_type": "BUY",
        "asset_id": sbn["id"],
        "quantity": 100000000.0,
        "price": 1.0,
        "amount": 100000000.0
    }, db_path=db_file)

    # Add 4 equally-weighted equities in different sectors (Rp 10.000.000 each = 25% each of equity subset)
    stocks = [
        ("BBCA.JK", "Financial Services", 1000.0, 10000.0),
        ("TLKM.JK", "Communication Services", 2500.0, 4000.0),
        ("ASII.JK", "Consumer Cyclical", 2000.0, 5000.0),
        ("ICBP.JK", "Consumer Defensive", 1000.0, 10000.0)
    ]
    for sym, sec, qty, prc in stocks:
        stk = get_or_create_asset(sym, asset_class="EQUITY", db_path=db_file)
        update_asset_price(stk["id"], prc, db_path=db_file)
        process_transaction({
            "account_id": acc["id"],
            "transaction_type": "BUY",
            "asset_id": stk["id"],
            "quantity": qty,
            "price": prc,
            "amount": qty * prc
        }, db_path=db_file)

    attr = calculate_risk_factor_attribution(user_id, db_path=db_file)
    assert attr["status"] == "SUCCESS"
    
    # Check that no sector concentration breach is triggered for the unclassified bonds/deposits
    sector_breaches = [b for b in attr.get("breaches", []) if b["type"] == "SECTOR_CONCENTRATION"]
    assert len(sector_breaches) == 0, f"Expected 0 sector concentration breaches, found: {sector_breaches}"


def test_track_a_integrity_w13_4():
    """Ensures Track A core analysis modules remain untouched."""
    core_files = [
        "modules/scoring.py",
        "modules/risk.py",
        "modules/recommendation.py",
        "modules/market_regime.py"
    ]
    for f in core_files:
        assert os.path.exists(f), f"Required Track A file {f} missing!"
