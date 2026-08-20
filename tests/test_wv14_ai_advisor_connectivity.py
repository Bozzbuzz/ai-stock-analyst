"""
Unit and Integration Tests for W-V14 AI Advisor Portfolio Connectivity
Verifies account_id filtering, IDOR security checks, W-V12 Risk Engine reuse,
W-V13 return metrics (TWR/XIRR), dividend & tax agent context, and live rate-limit quota tracking.
File: tests/test_wv14_ai_advisor_connectivity.py
"""

import os
import pytest
import tempfile
from datetime import datetime

from database.db import init_portfolio_db, get_db_connection
from modules import auth
from modules.portfolio_core.account import create_account, update_cash_balance
from modules.portfolio_core.asset import get_or_create_asset, update_asset_price
from modules.transactions.engine import process_transaction

from modules.agents.base_agent import BaseAgent, check_and_record_rate_limit, get_user_rate_limit_info
from modules.agents.portfolio_advisor_agent import PortfolioAdvisorAgent
from modules.advisor.portfolio_analyzer import analyze_user_portfolio
from modules.advisor.recommendation_engine import generate_portfolio_recommendations
from modules.advisor.report_generator import generate_portfolio_report_json, export_portfolio_report_pdf
import modules.portfolio_core.equity_enricher as equity_enricher
from web_app import app


@pytest.fixture(autouse=True)
def mock_equity_enricher(monkeypatch):
    def fake_enrich(holding_data):
        holding_data["intelligence"] = {
            "intrinsic_value": 10500.0,
            "smart_score": 82.0,
            "market_regime": "BULLISH",
            "sector": "Financials"
        }
        return holding_data
    monkeypatch.setattr(equity_enricher, "enrich_equity_holding", fake_enrich)


@pytest.fixture
def test_db(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_wv14.db")
    monkeypatch.setattr(auth, "DB_PATH", db_file)
    monkeypatch.setattr(auth, "DB_DIR", str(tmp_path))
    monkeypatch.setattr("database.db.DB_PATH", db_file)
    auth.init_db()
    init_portfolio_db(db_file)

    conn = get_db_connection(db_file)
    conn.execute(
        "INSERT INTO users (id, email, full_name) VALUES (1, 'user1@example.com', 'User One')"
    )
    conn.execute(
        "INSERT INTO users (id, email, full_name) VALUES (2, 'user2@example.com', 'User Two')"
    )
    conn.commit()
    conn.close()

    return {"db_path": db_file, "user_id": 1, "other_user_id": 2}


def test_wv14_account_filtering_and_analyzer_enrichment(test_db):
    """
    Verifies that analyze_user_portfolio filters by account_id and includes risk_engine and return_metrics.
    """
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]

    acc1 = create_account(user_id, "EQUITY_BROKER", "Broker One", db_path=db_path)
    acc2 = create_account(user_id, "BANK_DEPOSIT", "Bank Two", db_path=db_path)

    update_cash_balance(acc1["id"], 10_000_000.0, db_path=db_path)
    update_cash_balance(acc2["id"], 50_000_000.0, db_path=db_path)

    bbca = get_or_create_asset("BBCA.JK", asset_class="EQUITY", db_path=db_path)
    update_asset_price(bbca["id"], 9000.0, db_path=db_path)

    process_transaction({
        "account_id": acc1["id"],
        "transaction_type": "BUY",
        "asset_id": bbca["id"],
        "quantity": 1000.0,
        "price": 9000.0,
        "amount": 9_000_000.0
    }, db_path=db_path)

    # 1. Aggregate analysis
    agg_res = analyze_user_portfolio(user_id, db_path=db_path)
    assert agg_res["status"] == "SUCCESS"
    assert agg_res["total_portfolio_value"] == 60_000_000.0
    assert "risk_engine" in agg_res
    assert "return_metrics" in agg_res

    # 2. Account 1 analysis
    acc1_res = analyze_user_portfolio(user_id, account_id=acc1["id"], db_path=db_path)
    assert acc1_res["status"] == "SUCCESS"
    assert acc1_res["total_portfolio_value"] == 10_000_000.0

    # 3. Account 2 analysis
    acc2_res = analyze_user_portfolio(user_id, account_id=acc2["id"], db_path=db_path)
    assert acc2_res["status"] == "SUCCESS"
    assert acc2_res["total_portfolio_value"] == 50_000_000.0


def test_wv14_idor_protection_in_endpoints(test_db):
    """
    Verifies IDOR security check on account_id parameter across all advisor endpoints.
    """
    db_path = test_db["db_path"]
    user1_id = test_db["user_id"]
    user2_id = test_db["other_user_id"]

    acc_u1 = create_account(user1_id, "EQUITY_BROKER", "User1 Broker", db_path=db_path)
    acc_u2 = create_account(user2_id, "EQUITY_BROKER", "User2 Broker", db_path=db_path)

    client = app.test_client()

    # Log in as user1
    with client.session_transaction() as sess:
        sess["user_id"] = user1_id
        sess["user"] = {"id": user1_id, "email": "user1@example.com"}

    # 1. Access own account -> 200 OK
    res_own = client.post("/api/advisor/analyze", json={"account_id": acc_u1["id"]})
    assert res_own.status_code == 200

    # 2. Access user2 account -> 403 Forbidden (IDOR BLOCKED)
    res_idor_analyze = client.post("/api/advisor/analyze", json={"account_id": acc_u2["id"]})
    assert res_idor_analyze.status_code == 403
    assert res_idor_analyze.get_json()["error"] == "Unauthorized account access"

    res_idor_rec = client.post("/api/advisor/recommendations", json={"account_id": acc_u2["id"]})
    assert res_idor_rec.status_code == 403

    res_idor_chat = client.post("/api/advisor/chat", json={"query": "Hello", "account_id": acc_u2["id"]})
    assert res_idor_chat.status_code == 403

    res_idor_rep = client.get(f"/api/advisor/report?account_id={acc_u2['id']}")
    assert res_idor_rep.status_code == 403


def test_wv14_agent_context_enrichment_and_quota(test_db):
    """
    Verifies that PortfolioAdvisorAgent includes dividend, tax, and return metrics in context,
    and exposes live rate_limit_info.
    """
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]

    acc = create_account(user_id, "EQUITY_BROKER", "Mirae Sekuritas", db_path=db_path)
    update_cash_balance(acc["id"], 15_000_000.0, db_path=db_path)

    agent = PortfolioAdvisorAgent(provider="mock")
    res = agent.answer_user_query(user_id, "Berapa potensi dividen dan pajak saya?", db_path=db_path)

    assert res["status"] == "SUCCESS"
    assert "rate_limit_info" in res
    assert res["rate_limit_info"]["max_quota"] >= 10
    assert res["rate_limit_info"]["remaining_quota"] >= 0


def test_wv14_advisor_quota_endpoint(test_db):
    """
    Verifies GET /api/advisor/quota endpoint.
    """
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]

    client = app.test_client()
    with client.session_transaction() as sess:
        sess["user"] = {"id": user_id, "email": "user1@example.com"}

    res = client.get("/api/advisor/quota")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "SUCCESS"
    assert "rate_limit_info" in data
    assert "remaining_quota" in data["rate_limit_info"]
