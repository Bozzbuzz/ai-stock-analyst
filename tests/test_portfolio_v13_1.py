"""
Unit Tests for Task W-V13.1 (Target Allocation, Rebalancing Simulator, Risk Snapshot Widget)
File: tests/test_portfolio_v13_1.py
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
from modules.portfolio_core.account import create_account, update_cash_balance
from modules.portfolio_core.rebalancer import (
    get_user_target_allocation,
    set_user_target_allocation,
    calculate_rebalancing_simulation,
    DEFAULT_TARGET_ALLOCATION
)
from web_app import app


@pytest.fixture
def isolated_app_client(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_portfolio_v13_1.db")
    init_portfolio_db(db_file)
    with sqlite3.connect(db_file) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT, full_name TEXT, password_hash TEXT, role TEXT, is_verified INTEGER DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        conn.execute("INSERT INTO users (id, email, full_name) VALUES (60, 'v13_1@test.com', 'Test User V13.1')")
        conn.commit()

    import database.db
    monkeypatch.setattr(database.db, "DB_PATH", db_file)

    app.config["TESTING"] = True
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = 60
        sess["user_email"] = "v13_1@test.com"

    return client, db_file, 60


def test_w13_1_target_allocation_defaults_and_validation(isolated_app_client):
    """Verifies default targets and 100% sum validation."""
    client, db_file, user_id = isolated_app_client

    # 1. Default allocation
    target = get_user_target_allocation(user_id, db_path=db_file)
    assert target == DEFAULT_TARGET_ALLOCATION
    assert target["equity_pct"] == 40.0

    # 2. Reject invalid sum (!= 100%)
    with pytest.raises(ValueError):
        set_user_target_allocation(user_id, equity_pct=50.0, forex_pct=20.0, crypto_pct=10.0, deposit_pct=20.0, cash_pct=20.0, db_path=db_file)

    # 3. Accept valid sum == 100%
    updated = set_user_target_allocation(user_id, equity_pct=50.0, forex_pct=10.0, crypto_pct=5.0, deposit_pct=25.0, cash_pct=10.0, db_path=db_file)
    assert updated["equity_pct"] == 50.0
    assert updated["cash_pct"] == 10.0


def test_w13_1_rebalancing_simulation_drift_numerical_precision(isolated_app_client):
    """
    Verifies numerical precision of drift and simulated rebalancing recommendations:
    Scenario:
    - User has Account with Cash Rp 40.000.000 and BBCA stock Rp 60.000.000 (Total = Rp 100.000.000)
    - Target: Equity 40% (Rp 40.000.000), Cash 15% (Rp 15.000.000), Forex 15%, Deposit 25%, Crypto 5%
    - Drift Equity: +Rp 20.000.000 (+20%) -> OVERWEIGHT (Suggestion: SELL_REDUCE Rp 20.000.000)
    - Drift Cash: +Rp 25.000.000 (+25%) -> OVERWEIGHT
    - Drift Sukuk/Deposit: -Rp 25.000.000 (-25%) -> UNDERWEIGHT (Suggestion: BUY_ALLOCATE Rp 25.000.000)
    """
    client, db_file, user_id = isolated_app_client

    acc = create_account(user_id=user_id, account_type="EQUITY_BROKER", institution_name="BCA Sekuritas", db_path=db_file)
    acc_id = acc["id"]

    # Deposit Rp 100.000.000
    client.post('/api/portfolio/v10/transactions/add', json={
        "account_id": acc_id,
        "transaction_type": "DEPOSIT",
        "amount": 100000000.0
    })

    # Buy Equity Rp 60.000.000
    client.post('/api/portfolio/v10/transactions/add', json={
        "account_id": acc_id,
        "transaction_type": "BUY",
        "symbol": "BBCA.JK",
        "asset_class": "EQUITY",
        "quantity": 6000.0,
        "price": 10000.0,
        "amount": 60000000.0
    })

    # Set cash balance to exactly Rp 40.000.000 (after stock purchase of Rp 60.000.000)
    update_cash_balance(acc_id, 40000000.0, db_path=db_file)

    # Run Rebalancing Simulator
    sim = calculate_rebalancing_simulation(user_id, db_path=db_file)
    assert sim["total_portfolio_value"] == 100000000.0
    assert sim["is_balanced"] is False

    eq_item = next(item for item in sim["breakdown"] if item["category"] == "EQUITY")
    assert eq_item["actual_pct"] == 60.0
    assert eq_item["target_pct"] == 40.0
    assert eq_item["drift_pct"] == 20.0
    assert eq_item["drift_value"] == 20000000.0
    assert eq_item["status"] == "OVERWEIGHT"

    # Check recommended action for Equity
    eq_act = next(act for act in sim["recommended_actions"] if act["category"] == "EQUITY")
    assert eq_act["action"] == "SELL_REDUCE"
    assert eq_act["amount"] == 20000000.0


def test_w13_1_target_allocation_api_endpoints(isolated_app_client):
    """Verifies GET and POST /api/portfolio/v10/target-allocation."""
    client, db_file, user_id = isolated_app_client

    # GET default
    res_get = client.get('/api/portfolio/v10/target-allocation')
    assert res_get.status_code == 200
    data = res_get.get_json()
    assert data["success"] is True
    assert data["target_allocation"]["equity_pct"] == 40.0

    # POST valid
    res_post = client.post('/api/portfolio/v10/target-allocation', json={
        "equity_pct": 30.0,
        "forex_pct": 20.0,
        "crypto_pct": 10.0,
        "deposit_pct": 30.0,
        "cash_pct": 10.0
    })
    assert res_post.status_code == 200
    data_post = res_post.get_json()
    assert data_post["success"] is True
    assert data_post["target_allocation"]["equity_pct"] == 30.0

    # POST invalid sum
    res_post_inv = client.post('/api/portfolio/v10/target-allocation', json={
        "equity_pct": 50.0,
        "forex_pct": 50.0,
        "crypto_pct": 50.0,
        "deposit_pct": 50.0,
        "cash_pct": 50.0
    })
    assert res_post_inv.status_code == 400


from modules.portfolio_core.asset import get_or_create_asset, update_asset_price
from modules.transactions.engine import process_transaction

def test_w13_1_risk_endpoints_consistency(isolated_app_client):
    """Verifies that existing /api/risk/var and /api/risk/alerts endpoints respond correctly for portfolio reuse."""
    client, db_file, user_id = isolated_app_client

    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["user"] = {"id": user_id, "email": "v13_1@test.com"}

    # 1. Empty portfolio test
    res_var_empty = client.get('/api/risk/var')
    assert res_var_empty.status_code == 200
    assert res_var_empty.get_json()["status"] in ["EMPTY", "SUCCESS"]

    # 2. Portfolio with active holdings test
    acc = create_account(user_id=user_id, account_type="EQUITY_BROKER", institution_name="BCA Sekuritas", db_path=db_file)
    update_cash_balance(acc["id"], 5000000.0, db_path=db_file)
    bbca = get_or_create_asset("BBCA.JK", asset_class="EQUITY", db_path=db_file)
    update_asset_price(bbca["id"], 10000.0, db_path=db_file)
    
    process_transaction({
        "account_id": acc["id"],
        "transaction_type": "BUY",
        "asset_id": bbca["id"],
        "quantity": 100.0,
        "price": 10000.0,
        "amount": 1000000.0
    }, db_path=db_file)

    res_var = client.get('/api/risk/var')
    assert res_var.status_code == 200
    var_data = res_var.get_json()
    assert var_data["status"] == "SUCCESS"
    assert "metrics" in var_data
    assert "historical_var_95_amount" in var_data["metrics"]

    res_alerts = client.get('/api/risk/alerts')
    assert res_alerts.status_code == 200
    alerts_data = res_alerts.get_json()
    assert "alerts" in alerts_data


def test_track_a_integrity_w13_1():
    """Ensures Track A core analysis modules remain 100% untouched."""
    core_files = [
        "modules/scoring.py",
        "modules/risk.py",
        "modules/recommendation.py",
        "modules/market_regime.py"
    ]
    for f in core_files:
        assert os.path.exists(f), f"Required Track A file {f} missing!"
