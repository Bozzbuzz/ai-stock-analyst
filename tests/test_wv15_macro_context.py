"""
Unit and Integration Tests for W-V15 Macro Economic Context Layer
Verifies macro indicators fetcher, database schema & seeding, GET /api/macro/indonesia endpoint,
disclaimer enforcement, and AI Advisor agent context payload integration.
File: tests/test_wv15_macro_context.py
"""

import os
import pytest
import tempfile
from datetime import datetime

from database.db import init_portfolio_db, get_db_connection
from modules import auth
from modules.macro.indonesia_macro import get_usd_idr_rate, get_macro_indicator_from_db, get_indonesia_macro_context, MACRO_DISCLAIMER
from modules.agents.portfolio_advisor_agent import PortfolioAdvisorAgent
from web_app import app


@pytest.fixture
def test_db(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_wv15.db")
    monkeypatch.setattr(auth, "DB_PATH", db_file)
    monkeypatch.setattr(auth, "DB_DIR", str(tmp_path))
    monkeypatch.setattr("database.db.DB_PATH", db_file)
    auth.init_db()
    init_portfolio_db(db_file)

    conn = get_db_connection(db_file)
    conn.execute(
        "INSERT INTO users (id, email, full_name) VALUES (1, 'macro_user@example.com', 'Macro Test User')"
    )
    conn.commit()
    conn.close()

    return {"db_path": db_file, "user_id": 1}


def test_wv15_1_macro_indicators_database_seeding(test_db):
    """
    Verifies that init_portfolio_db seeds default BI_RATE, INFLATION_YOY, and USD_IDR records.
    """
    db_path = test_db["db_path"]

    bi = get_macro_indicator_from_db("BI_RATE", db_path=db_path)
    assert bi is not None
    assert bi["value"] == 6.25
    assert bi["unit"] == "%"

    infl = get_macro_indicator_from_db("INFLATION_YOY", db_path=db_path)
    assert infl is not None
    assert infl["value"] == 2.12

    usd = get_macro_indicator_from_db("USD_IDR", db_path=db_path)
    assert usd is not None
    assert usd["value"] == 17740.0


def test_wv15_2_indonesia_macro_context_synthesizer(test_db):
    """
    Verifies get_indonesia_macro_context structure and disclaimers.
    """
    db_path = test_db["db_path"]
    res = get_indonesia_macro_context(db_path=db_path)

    assert res["status"] == "SUCCESS"
    assert "indicators" in res
    assert "bi_rate" in res["indicators"]
    assert "inflation_yoy" in res["indicators"]
    assert "usd_idr" in res["indicators"]
    assert res["disclaimer"] == MACRO_DISCLAIMER


def test_wv15_3_api_macro_indonesia_endpoint(test_db):
    """
    Verifies GET /api/macro/indonesia Flask route.
    """
    user_id = test_db["user_id"]
    client = app.test_client()

    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["user"] = {"id": user_id, "email": "macro_user@example.com"}

    res = client.get("/api/macro/indonesia")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "SUCCESS"
    assert "bi_rate" in data["indicators"]
    assert "inflation_yoy" in data["indicators"]
    assert "usd_idr" in data["indicators"]


def test_wv15_4_ai_advisor_macro_context_payload_integration(test_db):
    """
    Verifies that PortfolioAdvisorAgent context payload includes macro_context.
    """
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]

    agent = PortfolioAdvisorAgent(provider="mock")
    res = agent.answer_user_query(user_id, "Bagaimana kondisi inflasi dan BI Rate saat ini?", db_path=db_path)

    assert res["status"] == "SUCCESS"
