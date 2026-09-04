"""
Unit and Integration Tests for W-V11.5 AI Portfolio Advisor Engine
Tests Agent Framework, Multi-Asset Portfolio Analyzer, Recommendation Engine,
Report Generator, Conversational Agent Dialog, and Web API Endpoints.
File: tests/test_wv11_5_ai_advisor.py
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

from modules.agents.base_agent import BaseAgent, check_and_record_rate_limit
from modules.agents.portfolio_advisor_agent import PortfolioAdvisorAgent
from modules.advisor.portfolio_analyzer import analyze_user_portfolio
from modules.advisor.recommendation_engine import generate_portfolio_recommendations
from modules.advisor.report_generator import generate_portfolio_report_json, export_portfolio_report_pdf
from web_app import app


@pytest.fixture
def test_db(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_w11_5.db")
    monkeypatch.setattr(auth, "DB_PATH", db_file)
    monkeypatch.setattr(auth, "DB_DIR", str(tmp_path))
    auth.init_db()
    init_portfolio_db(db_file)

    conn = get_db_connection(db_file)
    conn.execute(
        "INSERT INTO users (id, email, full_name) VALUES (1, 'advisor_user@example.com', 'Advisor Test User')"
    )
    conn.commit()
    conn.close()

    return {"db_path": db_file, "user_id": 1}


def test_w11_5_1_agent_framework_and_llm_dispatch():
    """
    Task W11.5-1: Verifies BaseAgent prompt execution, structured JSON parsing, memory buffer, and rate limits.
    """
    agent = BaseAgent(agent_name="TestAgent", provider="mock")
    assert agent.agent_name == "TestAgent"

    # 1. Test structured thinking
    schema = {"answer": "str", "confidence": "float"}
    res = agent.think("What should I buy?", response_schema=schema, user_id=99)
    assert res["status"] == "SUCCESS"
    assert "data" in res
    assert res["data"]["confidence"] == 92.0

    # 2. Test memory buffer
    agent.add_to_memory("user", "Hello advisor")
    agent.add_to_memory("assistant", "Hello investor")
    assert len(agent.memory_buffer) == 2
    assert agent.memory_buffer[0]["role"] == "user"

    # 3. Test rate limiting enforcement (max 10 queries per hour)
    user_test_id = 8888
    for _ in range(10):
        assert check_and_record_rate_limit(user_test_id) is True
    # 11th query should be blocked
    assert check_and_record_rate_limit(user_test_id) is False


def test_w11_5_2_portfolio_analyzer_10_metrics(test_db):
    """
    Task W11.5-2: Validates Portfolio Analyzer multi-asset calculations and 10+ verified metrics.
    """
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]

    acc_sec = create_account(user_id, "EQUITY_BROKER", "Mandiri Sekuritas", db_path=db_path)
    acc_dep = create_account(user_id, "BANK_DEPOSIT", "BCA Deposito", db_path=db_path)
    acc_sec_id = acc_sec["id"]
    acc_dep_id = acc_dep["id"]

    # Deposit cash (50M into broker so 2x 9M buys easily succeed)
    update_cash_balance(acc_sec_id, 50_000_000.0, db_path=db_path)
    update_cash_balance(acc_dep_id, 20_000_000.0, db_path=db_path)

    # Buy equities
    bbca = get_or_create_asset("BBCA.JK", asset_class="EQUITY", db_path=db_path)
    bbri = get_or_create_asset("BBRI.JK", asset_class="EQUITY", db_path=db_path)
    tlkm = get_or_create_asset("TLKM.JK", asset_class="EQUITY", db_path=db_path)

    update_asset_price(bbca["id"], 9500.0, db_path=db_path)
    update_asset_price(bbri["id"], 4800.0, db_path=db_path)
    update_asset_price(tlkm["id"], 3100.0, db_path=db_path)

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

    # Run Analysis
    res = analyze_user_portfolio(user_id, db_path=db_path)
    assert res["status"] == "SUCCESS"
    assert res["total_portfolio_value"] > 0
    assert res["total_cash_balance"] == 52_000_000.0
    assert "asset_allocation" in res
    assert "sector_allocation" in res
    assert "concentration_risk" in res
    assert "track_a_metrics" in res
    assert "risk_alerts" in res
    assert res["concentration_risk"]["hhi_index"] > 0


def test_w11_5_3_recommendation_engine_buy_hold_sell(test_db):
    """
    Task W11.5-3: Validates BUY/HOLD/SELL recommendation generation with confidence scores.
    """
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]

    acc = create_account(user_id, "EQUITY_BROKER", "Stockbit", db_path=db_path)
    acc_id = acc["id"]
    update_cash_balance(acc_id, 5_000_000.0, db_path=db_path)

    # Setup 3 stocks with different characteristics
    bbca = get_or_create_asset("BBCA.JK", asset_class="EQUITY", db_path=db_path)
    bbri = get_or_create_asset("BBRI.JK", asset_class="EQUITY", db_path=db_path)
    
    update_asset_price(bbca["id"], 9500.0, db_path=db_path)
    update_asset_price(bbri["id"], 4500.0, db_path=db_path)

    process_transaction({
        "account_id": acc_id,
        "transaction_type": "BUY",
        "asset_id": bbca["id"],
        "quantity": 500.0,
        "price": 9500.0,
        "amount": 4_750_000.0
    }, db_path=db_path)

    recs = generate_portfolio_recommendations(user_id, force_refresh=True, db_path=db_path)
    assert recs["status"] == "SUCCESS"
    assert recs["total_recommendations"] >= 1
    
    all_recs = recs["buy_recommendations"] + recs["hold_recommendations"] + recs["sell_recommendations"]
    for r in all_recs:
        assert 0 <= r["confidence_score"] <= 100
        assert r["action"] in ("BUY", "HOLD", "SELL", "TRIM")
        assert len(r["rationale"]) > 5


def test_w11_5_4_report_generator_json_and_pdf(test_db, tmp_path):
    """
    Task W11.5-4: Generates structured JSON report and PDF export.
    """
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]

    acc = create_account(user_id, "EQUITY_BROKER", "Indo Premier", db_path=db_path)
    update_cash_balance(acc["id"], 15_000_000.0, db_path=db_path)

    # JSON Report
    report_json = generate_portfolio_report_json(user_id, db_path=db_path)
    assert "report_id" in report_json
    assert "executive_summary" in report_json
    assert "ai_recommendations" in report_json

    # PDF Report
    from pypdf import PdfReader
    pdf_out = str(tmp_path / "test_advisor_report.pdf")
    generated_path = export_portfolio_report_pdf(user_id, output_path=pdf_out, db_path=db_path)
    assert os.path.exists(generated_path)
    assert os.path.getsize(generated_path) > 0

    # Verify real text content exists in generated PDF (Bug #3 fix)
    reader = PdfReader(generated_path)
    assert len(reader.pages) >= 1
    extracted_text = "".join(page.extract_text() or "" for page in reader.pages)
    assert len(extracted_text.strip()) > 100
    assert "AI PORTFOLIO ADVISOR REPORT" in extracted_text
    assert "EXECUTIVE SUMMARY" in extracted_text
    assert f"User ID   : {user_id}" in extracted_text
    assert "Rp 15,000,000.00" in extracted_text


def test_w11_5_5_portfolio_advisor_agent_dialog(test_db):
    """
    Task W11.5-5: Tests conversational advisor agent across 3 key queries with context injection.
    """
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]

    acc = create_account(user_id, "EQUITY_BROKER", "Mirae Asset", db_path=db_path)
    update_cash_balance(acc["id"], 25_000_000.0, db_path=db_path)

    agent = PortfolioAdvisorAgent(provider="mock")

    # Query 1
    res1 = agent.answer_user_query(user_id, "What should I buy?", db_path=db_path)
    assert res1["status"] == "SUCCESS"
    assert len(res1["answer"]) > 10

    # Query 2
    res2 = agent.answer_user_query(user_id, "Is my portfolio diversified?", db_path=db_path)
    assert res2["status"] == "SUCCESS"
    assert "diversifikasi" in res2["answer"].lower() or "diversified" in res2["answer"].lower()

    # Query 3
    res3 = agent.answer_user_query(user_id, "Explain the SELL recommendation for BBCA.", db_path=db_path)
    assert res3["status"] == "SUCCESS"
    assert "sell" in res3["answer"].lower() or "trim" in res3["answer"].lower()

    assert len(agent.memory_buffer) >= 6  # 3 user turns + 3 assistant turns


def test_w11_5_6_advisor_web_api_endpoints(test_db):
    """
    Task W11.5-6: Validates Flask web endpoints for advisor dashboard, analysis, chat, and report.
    """
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]
    create_account(user_id, "EQUITY_BROKER", "Web Test Sekuritas", db_path=db_path)

    client = app.test_client()

    with client.session_transaction() as sess:
        sess["user"] = {"id": user_id, "email": "advisor_user@example.com"}

    # 1. GET /advisor
    res_page = client.get("/advisor")
    assert res_page.status_code == 200
    assert b"AI Portfolio Advisor" in res_page.data

    # 2. POST /api/advisor/analyze
    res_an = client.post("/api/advisor/analyze")
    assert res_an.status_code == 200
    an_data = res_an.get_json()
    assert an_data["status"] in ("SUCCESS", "EMPTY")

    # 3. POST /api/advisor/recommendations
    res_rec = client.post("/api/advisor/recommendations", json={"force_refresh": True})
    assert res_rec.status_code == 200
    rec_data = res_rec.get_json()
    assert rec_data["status"] in ("SUCCESS", "EMPTY")

    # 4. POST /api/advisor/chat
    res_chat = client.post("/api/advisor/chat", json={"query": "Is my portfolio diversified?"})
    assert res_chat.status_code == 200
    chat_data = res_chat.get_json()
    assert chat_data["status"] == "SUCCESS"

    # 5. GET /api/advisor/report (JSON)
    res_rep = client.get("/api/advisor/report?format=json")
    assert res_rep.status_code == 200
    rep_data = res_rep.get_json()
    assert "executive_summary" in rep_data
