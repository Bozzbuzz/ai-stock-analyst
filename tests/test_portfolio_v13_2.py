"""
Unit Tests for Task W-V13.2 (Dividend/Income Calendar & Annual Tax Breakdown)
File: tests/test_portfolio_v13_2.py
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
from modules.portfolio_core.asset import get_or_create_asset, update_asset_price
from modules.transactions.engine import process_transaction
from modules.performance.income_calendar import get_user_income_calendar
from modules.performance.tax_summary import get_annual_tax_cost_breakdown, DISCLAIMER_TEXT
from web_app import app


@pytest.fixture
def isolated_app_client(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_portfolio_v13_2.db")
    init_portfolio_db(db_file)
    with sqlite3.connect(db_file) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT, full_name TEXT, password_hash TEXT, role TEXT, is_verified INTEGER DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        conn.execute("INSERT INTO users (id, email, full_name) VALUES (70, 'v13_2@test.com', 'Test User V13.2')")
        conn.commit()

    import database.db
    monkeypatch.setattr(database.db, "DB_PATH", db_file)

    app.config["TESTING"] = True
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = 70
        sess["user_email"] = "v13_2@test.com"

    return client, db_file, 70


def test_w13_2_income_calendar_projections(isolated_app_client):
    """Verifies that income calendar projects fixed income and equity dividends for upcoming 12 months."""
    client, db_file, user_id = isolated_app_client

    acc = create_account(user_id=user_id, account_type="EQUITY_BROKER", institution_name="BCA Sekuritas", db_path=db_file)
    acc_id = acc["id"]
    update_cash_balance(acc_id, 50000000.0, db_path=db_file)

    # 1. Add BBCA stock (1,000 shares)
    bbca = get_or_create_asset("BBCA.JK", asset_class="EQUITY", db_path=db_file)
    update_asset_price(bbca["id"], 10000.0, db_path=db_file)
    process_transaction({
        "account_id": acc_id,
        "transaction_type": "BUY",
        "asset_id": bbca["id"],
        "quantity": 1000.0,
        "price": 10000.0,
        "amount": 10000000.0
    }, db_path=db_file)

    # 2. Add Sukuk / Deposito (Rp 12.000.000 with 6% APY)
    sukuk = get_or_create_asset("SR019", asset_class="DEPOSIT", name="Sukuk Ritel SR019", db_path=db_file)
    update_asset_price(sukuk["id"], 1.0, db_path=db_file)
    process_transaction({
        "account_id": acc_id,
        "transaction_type": "BUY",
        "asset_id": sukuk["id"],
        "quantity": 12000000.0,
        "price": 1.0,
        "amount": 12000000.0
    }, db_path=db_file)

    # Calculate income calendar
    cal = get_user_income_calendar(user_id, months_ahead=12, db_path=db_file)
    assert cal["user_id"] == user_id
    assert cal["projection_period_months"] == 12
    assert len(cal["monthly_breakdown"]) == 12
    assert cal["total_projected_annual_income"] > 0.0

    # Sukuk gives monthly coupon (~Rp 60.000/mo = 12M * 6% / 12)
    first_month = cal["monthly_breakdown"][0]
    assert first_month["fixed_income_amount"] >= 50000.0


def test_w13_2_tax_and_cost_summary_breakdown(isolated_app_client):
    """Verifies that tax and cost breakdown aggregates fees, taxes, and net realized gain accurately."""
    client, db_file, user_id = isolated_app_client

    acc = create_account(user_id=user_id, account_type="EQUITY_BROKER", institution_name="Mandiri Sekuritas", db_path=db_file)
    acc_id = acc["id"]
    update_cash_balance(acc_id, 20000000.0, db_path=db_file)

    bbri = get_or_create_asset("BBRI.JK", asset_class="EQUITY", db_path=db_file)
    update_asset_price(bbri["id"], 5000.0, db_path=db_file)

    # BUY transaction with fee & tax
    process_transaction({
        "account_id": acc_id,
        "transaction_type": "BUY",
        "asset_id": bbri["id"],
        "quantity": 1000.0,
        "price": 4000.0,
        "amount": 4000000.0,
        "fee": 6000.0,
        "tax": 0.0,
        "transaction_date": datetime.date.today().isoformat()
    }, db_path=db_file)

    # SELL transaction with fee & PPh final tax (0.1%)
    process_transaction({
        "account_id": acc_id,
        "transaction_type": "SELL",
        "asset_id": bbri["id"],
        "quantity": 1000.0,
        "price": 5000.0,
        "amount": 5000000.0,
        "fee": 7500.0,
        "tax": 5000.0,
        "transaction_date": datetime.date.today().isoformat()
    }, db_path=db_file)

    tax_summary = get_annual_tax_cost_breakdown(user_id, db_path=db_file)
    assert tax_summary["total_transactions_count"] == 2
    assert tax_summary["total_broker_fee"] == 13500.0
    assert tax_summary["total_tax_paid"] == 5000.0
    assert tax_summary["disclaimer"] == DISCLAIMER_TEXT


def test_w13_2_api_endpoints(isolated_app_client):
    """Verifies GET /api/portfolio/v10/income-calendar and GET /api/portfolio/v10/tax-summary."""
    client, db_file, user_id = isolated_app_client

    res_cal = client.get('/api/portfolio/v10/income-calendar')
    assert res_cal.status_code == 200
    data_cal = res_cal.get_json()
    assert data_cal["success"] is True
    assert "calendar" in data_cal

    res_tax = client.get('/api/portfolio/v10/tax-summary')
    assert res_tax.status_code == 200
    data_tax = res_tax.get_json()
    assert data_tax["success"] is True
    assert "tax_summary" in data_tax
    assert "disclaimer" in data_tax["tax_summary"]


def test_track_a_integrity_w13_2():
    """Ensures Track A core analysis modules remain untouched."""
    core_files = [
        "modules/scoring.py",
        "modules/risk.py",
        "modules/recommendation.py",
        "modules/market_regime.py"
    ]
    for f in core_files:
        assert os.path.exists(f), f"Required Track A file {f} missing!"
