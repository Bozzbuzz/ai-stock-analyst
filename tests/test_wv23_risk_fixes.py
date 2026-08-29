"""
Unit and Integration Test Suite for Task W-V23:
1. Stress test worst-case scenario correctly considers both macro and historical scenarios.
2. Correlation matrix is strictly symmetric for all asset pairs.
File: tests/test_wv23_risk_fixes.py
"""

import os
import pytest
from web_app import app
from database.db import init_portfolio_db
import database.db as db_mod
import modules.auth as auth
from modules.portfolio_core.account import create_account
from modules.transactions.models import record_transaction
from modules.risk_management.correlation_risk import calculate_correlation_risk_metrics


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Fixture providing an isolated test database and configured Flask test client."""
    db_file = str(tmp_path / "test_wv23_users.db")
    monkeypatch.setattr(db_mod, "DB_PATH", db_file)
    monkeypatch.setattr(auth, "DB_PATH", db_file)
    monkeypatch.setattr(auth, "DB_DIR", str(tmp_path))

    init_portfolio_db(db_path=db_file)
    auth.init_db()

    app.config["TESTING"] = True
    app.config["SECRET_KEY"] = "wv23-test-secret-key"

    with app.test_client() as test_client:
        yield test_client, db_file


def _login_user(client, email="wv23_user@example.com", password="Password123!", full_name="User W-V23"):
    """Helper to create and authenticate a test user."""
    auth.register_user(email, password, full_name)
    user, err = auth.authenticate_user(email, password)
    assert err is None
    with client.session_transaction() as sess:
        sess["user_id"] = user["id"]
        sess["user_email"] = user["email"]
        sess["user_name"] = user["full_name"]
        sess["user_role"] = user["role"]
    return user


def test_stress_test_worst_case_picks_historical_scenario_when_most_severe(client):
    """
    Test that worst_case_scenario combines both macro and historical scenarios.
    For a portfolio heavily weighted in CRYPTO (e.g. Rp 1 Billion crypto + Rp 5M equity + Rp 50M cash),
    the historical scenario 'Tech Selloff & Crypto Winter (2022)' has ~ -61.7% loss,
    which is far more severe than the macro 'Market Crash (-30% Equity Shock)' (~ -38.1% loss).
    """
    c, db_file = client
    user = _login_user(c, email="stress_worst@test.com")

    # Create account
    acc = create_account(user["id"], "CRYPTO_EXCHANGE", "Indodax", db_path=db_file)

    # 1. Deposit Rp 50,000,000 cash
    c.post("/api/portfolio/v10/transactions/add", json={
        "account_id": acc["id"],
        "transaction_type": "DEPOSIT",
        "amount": 50000000.0,
        "quantity": 1.0,
        "price": 50000000.0
    })

    # 2. Buy EQUITY Rp 5,000,000
    c.post("/api/portfolio/v10/transactions/add", json={
        "account_id": acc["id"],
        "transaction_type": "BUY",
        "symbol": "BBCA.JK",
        "asset_class": "EQUITY",
        "quantity": 500.0,
        "price": 10000.0,
        "amount": 5000000.0
    })

    # 3. Buy CRYPTO Rp 1,000,000,000
    c.post("/api/portfolio/v10/transactions/add", json={
        "account_id": acc["id"],
        "transaction_type": "BUY",
        "symbol": "BTC",
        "asset_class": "CRYPTO",
        "quantity": 1.0,
        "price": 1000000000.0,
        "amount": 1000000000.0
    })

    # Fetch stress test results
    resp = c.get("/api/risk/stress-test")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "SUCCESS"

    macro_scenarios = data["macro_scenarios"]
    hist_scenarios = data["historical_scenarios"]
    assert len(macro_scenarios) == 5
    assert len(hist_scenarios) == 3

    # Worst case must be selected from all 8 scenarios
    worst_name = data["worst_case_scenario"]
    worst_loss_pct = data["worst_case_loss_pct"]
    worst_loss_amount = data["worst_case_loss_amount"]

    # Verify that the historical scenario (Crypto Winter) was chosen
    assert "Tech Selloff & Crypto Winter" in worst_name or "2022" in worst_name
    assert worst_loss_pct > 50.0  # ~61.7% loss
    assert worst_loss_amount > 600000000.0  # > Rp 600M loss

    # Verify that worst_loss_pct is >= all other scenario loss percentages
    for sc in macro_scenarios + hist_scenarios:
        assert worst_loss_pct >= sc["projected_loss_pct"]


def test_correlation_matrix_strict_symmetry_multi_asset(client):
    """
    Test that calculate_correlation_risk_metrics generates a perfectly symmetric correlation matrix
    where corr_matrix[A][B] == corr_matrix[B][A] for any pair of assets (5 distinct assets).
    """
    c, db_file = client
    user = _login_user(c, email="corr_direct@test.com")
    acc = create_account(user["id"], "EQUITY_BROKER", "BCA Sekuritas", db_path=db_file)

    test_assets = [
        ("BBCA.JK", "EQUITY", 1000.0, 10000.0),
        ("BBRI.JK", "EQUITY", 1000.0, 5000.0),
        ("TLKM.JK", "EQUITY", 1000.0, 3000.0),
        ("BTC", "CRYPTO", 0.1, 1000000000.0),
        ("USD/IDR", "FOREX", 100.0, 16000.0)
    ]

    for sym, cls, qty, prc in test_assets:
        c.post("/api/portfolio/v10/transactions/add", json={
            "account_id": acc["id"],
            "transaction_type": "BUY",
            "symbol": sym,
            "asset_class": cls,
            "quantity": qty,
            "price": prc,
            "amount": qty * prc
        })

    res = calculate_correlation_risk_metrics(user_id=user["id"], db_path=db_file)
    assert res["status"] == "SUCCESS"
    matrix = res["correlation_matrix"]
    symbols = list(matrix.keys())
    assert len(symbols) >= 5

    # Check diagonal and strict symmetry across all pairs (sym1, sym2)
    for sym1 in symbols:
        assert matrix[sym1][sym1] == 1.0
        for sym2 in symbols:
            corr_12 = matrix[sym1][sym2]
            corr_21 = matrix[sym2][sym1]
            assert corr_12 == corr_21, f"Asymmetry found: {sym1}->{sym2} ({corr_12}) != {sym2}->{sym1} ({corr_21})"

    metrics = res["metrics"]
    assert -1.0 <= metrics["average_normal_correlation"] <= 1.0
    assert -1.0 <= metrics["average_distress_tail_correlation"] <= 1.0


def test_correlation_matrix_api_symmetry(client):
    """Test /api/risk/correlation endpoint returns symmetric matrix for multi-asset portfolio."""
    c, db_file = client
    user = _login_user(c, email="corr_sym@test.com")
    acc = create_account(user["id"], "EQUITY_BROKER", "BCA Sekuritas", db_path=db_file)

    # Add 3 distinct assets
    for sym, cls in [("BBCA.JK", "EQUITY"), ("BTC", "CRYPTO"), ("USD/IDR", "FOREX")]:
        c.post("/api/portfolio/v10/transactions/add", json={
            "account_id": acc["id"],
            "transaction_type": "BUY",
            "symbol": sym,
            "asset_class": cls,
            "quantity": 10.0,
            "price": 100000.0,
            "amount": 1000000.0
        })

    resp = c.get("/api/risk/correlation")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "SUCCESS"

    matrix = data["correlation_matrix"]
    symbols = list(matrix.keys())
    assert len(symbols) >= 3

    for sym1 in symbols:
        for sym2 in symbols:
            assert matrix[sym1][sym2] == matrix[sym2][sym1], (
                f"API Asymmetry: {sym1}->{sym2} ({matrix[sym1][sym2]}) != {sym2}->{sym1} ({matrix[sym2][sym1]})"
            )
