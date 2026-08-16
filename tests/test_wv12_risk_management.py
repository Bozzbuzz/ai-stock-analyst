"""
Unit & Integration Test Suite for Task W-V12 — Risk Management & Portfolio Stress Testing
Covers:
1. Value at Risk (VaR 95/99) & Expected Shortfall (ES)
2. Macro & Historical Stress Scenarios
3. Drawdown & Recovery Trajectory Analysis
4. Correlation Risk & Tail Breakdown
5. Risk Factor Attribution & Concentration Breaches
6. Risk Alerts System & Flask API Endpoints
File: tests/test_wv12_risk_management.py
"""

import os
import tempfile
import pytest
import modules.auth as auth
from database.db import init_portfolio_db, get_db_connection
from modules.portfolio_core.account import create_account, update_cash_balance
from modules.portfolio_core.asset import get_or_create_asset, update_asset_price
from modules.transactions.engine import process_transaction
from modules.risk_management.var_engine import calculate_portfolio_var, calculate_marginal_var
from modules.risk_management.stress_scenarios import run_macro_stress_tests, run_historical_stress_tests
from modules.risk_management.drawdown_analysis import analyze_portfolio_drawdown
from modules.risk_management.correlation_risk import calculate_correlation_risk_metrics
from modules.risk_management.risk_attribution import calculate_risk_factor_attribution
from modules.risk_management.alerts import check_risk_alerts
from web_app import app


@pytest.fixture
def test_db(tmp_path, monkeypatch):
    """Initializes an isolated temporary SQLite database for W-V12 tests."""
    db_file = str(tmp_path / "test_wv12.db")
    monkeypatch.setattr(auth, "DB_PATH", db_file)
    monkeypatch.setattr(auth, "DB_DIR", str(tmp_path))
    import database.db
    monkeypatch.setattr(database.db, "DB_PATH", db_file)
    
    auth.init_db()
    init_portfolio_db(db_file)

    conn = get_db_connection(db_file)
    conn.execute(
        "INSERT INTO users (id, email, full_name) VALUES (1, 'risk_tester@example.com', 'Risk Tester')"
    )
    conn.commit()
    conn.close()

    return {"db_path": db_file, "user_id": 1}


def _setup_multi_asset_test_portfolio(test_db):
    """Helper to populate a standard 3-asset multi-account portfolio."""
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]

    acc_sec = create_account(user_id, "EQUITY_BROKER", "Mandiri Sekuritas", db_path=db_path)
    acc_dep = create_account(user_id, "BANK_DEPOSIT", "BCA Deposito", db_path=db_path)
    acc_sec_id = acc_sec["id"]
    acc_dep_id = acc_dep["id"]

    # Fund accounts: 60M in Broker, 20M in Bank Deposit
    update_cash_balance(acc_sec_id, 60_000_000.0, db_path=db_path)
    update_cash_balance(acc_dep_id, 20_000_000.0, db_path=db_path)

    # Assets
    bbca = get_or_create_asset("BBCA.JK", asset_class="EQUITY", db_path=db_path)
    bbri = get_or_create_asset("BBRI.JK", asset_class="EQUITY", db_path=db_path)
    tlkm = get_or_create_asset("TLKM.JK", asset_class="EQUITY", db_path=db_path)

    update_asset_price(bbca["id"], 9500.0, db_path=db_path)
    update_asset_price(bbri["id"], 4800.0, db_path=db_path)
    update_asset_price(tlkm["id"], 3100.0, db_path=db_path)

    # Transactions
    process_transaction({
        "account_id": acc_sec_id,
        "transaction_type": "BUY",
        "asset_id": bbca["id"],
        "quantity": 1000.0,
        "price": 9000.0,
        "amount": 9_000_000.0
    }, db_path=db_path)

    process_transaction({
        "account_id": acc_sec_id,
        "transaction_type": "BUY",
        "asset_id": bbri["id"],
        "quantity": 2000.0,
        "price": 4500.0,
        "amount": 9_000_000.0
    }, db_path=db_path)

    return {
        "acc_sec_id": acc_sec_id,
        "acc_dep_id": acc_dep_id,
        "assets": [bbca, bbri, tlkm]
    }


def test_w12_1_var_and_expected_shortfall_calculations(test_db):
    """
    Task W12-1: Validates Historical & Parametric VaR (95/99) and Expected Shortfall.
    """
    _setup_multi_asset_test_portfolio(test_db)
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]

    res = calculate_portfolio_var(user_id, db_path=db_path)
    assert res["status"] == "SUCCESS"
    assert res["portfolio_value"] > 0

    m = res["metrics"]
    # Check metric presence
    assert "historical_var_95_daily_pct" in m
    assert "historical_var_99_daily_pct" in m
    assert "expected_shortfall_95_pct" in m
    assert "expected_shortfall_99_pct" in m
    assert "parametric_var_95_daily_pct" in m

    # Mathematical consistency checks
    # 99% VaR must be greater than or equal to 95% VaR
    assert m["historical_var_99_daily_pct"] >= m["historical_var_95_daily_pct"]
    # Expected Shortfall (tail mean) must be greater than or equal to VaR threshold
    assert m["expected_shortfall_95_pct"] >= m["historical_var_95_daily_pct"]
    assert m["expected_shortfall_99_pct"] >= m["historical_var_99_daily_pct"]

    # Marginal contributions check
    marg = res["marginal_contributions"]
    assert "EQUITY" in marg
    assert "CASH" in marg
    assert marg["CASH"]["marginal_contribution_pct"] == 0.0


def test_w12_2_stress_testing_5_macro_and_3_historical_scenarios(test_db):
    """
    Task W12-2: Validates 5 macro stress scenarios and 3 historical crises simulations.
    """
    _setup_multi_asset_test_portfolio(test_db)
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]

    # Macro stress tests
    macro = run_macro_stress_tests(user_id, db_path=db_path)
    assert macro["status"] == "SUCCESS"
    assert len(macro["scenarios"]) == 5

    scenario_keys = [s["scenario_key"] for s in macro["scenarios"]]
    assert "MARKET_CRASH" in scenario_keys
    assert "LIQUIDITY_CRISIS" in scenario_keys
    assert "INFLATION_SPIKE" in scenario_keys
    assert "GEOPOLITICAL_EVENT" in scenario_keys
    assert "INTEREST_RATE_SHOCK" in scenario_keys

    for s in macro["scenarios"]:
        assert 0.0 <= s["projected_loss_pct"] <= 60.0
        assert s["projected_loss_amount"] >= 0.0
        assert "resilience_rating" in s

    # Historical stress tests
    hist = run_historical_stress_tests(user_id, db_path=db_path)
    assert hist["status"] == "SUCCESS"
    assert len(hist["scenarios"]) == 3

    hist_keys = [s["scenario_key"] for s in hist["scenarios"]]
    assert "COVID_19_CRASH_2020" in hist_keys
    assert "TECH_SELLOFF_INFLATION_2022" in hist_keys
    assert "BANKING_CRISIS_2023" in hist_keys


def test_w12_3_drawdown_and_recovery_trajectory(test_db):
    """
    Task W12-3: Validates Maximum Drawdown, peak-to-trough path, and recovery time.
    """
    _setup_multi_asset_test_portfolio(test_db)
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]

    res = analyze_portfolio_drawdown(user_id, db_path=db_path)
    assert res["status"] == "SUCCESS"
    assert "max_drawdown" in res

    mdd = res["max_drawdown"]
    assert mdd["mdd_pct"] >= 0.0
    assert mdd["mdd_amount"] >= 0.0
    assert "peak_date" in mdd
    assert "trough_date" in mdd
    assert mdd["trough_duration_days"] >= 0

    cur_state = res["current_drawdown_state"]
    assert "is_in_drawdown" in cur_state
    assert "estimated_recovery_days" in cur_state
    assert "asset_class_attribution" in res


def test_w12_4_correlation_risk_and_tail_breakdown(test_db):
    """
    Task W12-4: Validates rolling correlation matrix, tail dependence, and breakdown flags.
    """
    _setup_multi_asset_test_portfolio(test_db)
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]

    res = calculate_correlation_risk_metrics(user_id, db_path=db_path)
    assert res["status"] in ("SUCCESS", "SINGLE_ASSET")
    assert "correlation_matrix" in res

    m = res["metrics"]
    assert "average_normal_correlation" in m
    assert "average_distress_tail_correlation" in m
    assert "tail_dependence_pct" in m
    assert "correlation_breakdown_flag" in m
    # Tail correlation in panic selloff must be higher than or equal to normal correlation
    assert m["average_distress_tail_correlation"] >= m["average_normal_correlation"]


def test_w12_5_risk_factor_attribution_and_concentration_breaches(test_db):
    """
    Task W12-5: Validates risk factor decomposition and limits compliance breaches.
    """
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]

    # Setup concentrated portfolio with high single-stock weight (> 50%)
    acc = create_account(user_id, "EQUITY_BROKER", "Concentrated Broker", db_path=db_path)
    update_cash_balance(acc["id"], 100_000_000.0, db_path=db_path)

    bbca = get_or_create_asset("BBCA.JK", asset_class="EQUITY", db_path=db_path)
    update_asset_price(bbca["id"], 10000.0, db_path=db_path)

    process_transaction({
        "account_id": acc["id"],
        "transaction_type": "BUY",
        "asset_id": bbca["id"],
        "quantity": 8000.0,
        "price": 10000.0,
        "amount": 80_000_000.0
    }, db_path=db_path)

    res = calculate_risk_factor_attribution(user_id, db_path=db_path)
    assert res["status"] == "SUCCESS"
    assert "factor_attribution" in res

    # 5 Factors check
    factors = res["factor_attribution"]
    assert "Market Beta Exposure" in factors
    assert "Single-Stock Concentration" in factors
    assert "Sector Concentration" in factors
    assert "Asset Liquidity Risk" in factors
    assert "Macro Regime Volatility" in factors

    # Check that sum of weights is approximately 100%
    total_w = sum(f["contribution_pct"] for f in factors.values())
    assert 99.0 <= total_w <= 101.0

    # Assert limit breaches triggered for high concentration
    breaches = res["breaches"]
    breach_types = [b["type"] for b in breaches]
    assert "SINGLE_ASSET_CONCENTRATION" in breach_types


def test_w12_6_risk_alerts_and_web_api_endpoints(test_db):
    """
    Task W12-6: Validates real-time alerts logic and Flask HTTP routes.
    """
    _setup_multi_asset_test_portfolio(test_db)
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]

    # 1. Alert Check Function
    alerts_data = check_risk_alerts(user_id, db_path=db_path)
    assert alerts_data["status"] == "SUCCESS"
    assert "portfolio_health_score" in alerts_data
    assert 0 <= alerts_data["portfolio_health_score"] <= 100
    assert "alerts" in alerts_data

    # 2. Flask Client HTTP Tests
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["user"] = {"id": user_id, "email": "risk_tester@example.com"}

    # Page view
    res_page = client.get("/risk")
    assert res_page.status_code == 200
    assert b"Risk Management" in res_page.data

    # API: VaR
    res_var = client.get("/api/risk/var")
    assert res_var.status_code == 200
    assert res_var.get_json()["status"] == "SUCCESS"

    # API: Stress Test
    res_stress = client.get("/api/risk/stress-test")
    assert res_stress.status_code == 200
    assert len(res_stress.get_json()["macro_scenarios"]) == 5

    # API: Drawdown
    res_dd = client.get("/api/risk/drawdown")
    assert res_dd.status_code == 200
    assert res_dd.get_json()["status"] == "SUCCESS"

    # API: Correlation
    res_corr = client.get("/api/risk/correlation")
    assert res_corr.status_code == 200
    assert res_corr.get_json()["status"] in ("SUCCESS", "SINGLE_ASSET")

    # API: Attribution
    res_attr = client.get("/api/risk/attribution")
    assert res_attr.status_code == 200
    assert res_attr.get_json()["status"] == "SUCCESS"

    # API: Alerts
    res_al = client.get("/api/risk/alerts")
    assert res_al.status_code == 200
    assert res_al.get_json()["status"] == "SUCCESS"
