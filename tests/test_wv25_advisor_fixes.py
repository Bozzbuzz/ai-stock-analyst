"""
Unit & Integration Tests for W-V25 AI Advisor Bug Fixes:
1. Bug #1: Quantity inclusion in holding_weights, correct per-share price proxy, positive fair value upside (+20.0%) and BUY recommendation classification.
2. Bug #2: Proper import of calculate_user_return_metrics, eliminating ImportError/warning, returning valid non-zero TWR & XIRR metrics.
3. Bug #3: PDF Report generation producing non-empty, multi-page structured document with verifiable extracted text.
File: tests/test_wv25_advisor_fixes.py
"""

import os
import io
import pytest
from unittest.mock import patch
from pypdf import PdfReader

from modules import auth
from database.db import init_portfolio_db, get_db_connection
from modules.portfolio_core.account import create_account, update_cash_balance
from modules.portfolio_core.asset import get_or_create_asset, update_asset_price
from modules.transactions.engine import process_transaction
from modules.advisor.portfolio_analyzer import analyze_user_portfolio
from modules.advisor.recommendation_engine import generate_portfolio_recommendations
from modules.advisor.report_generator import generate_portfolio_report_json, export_portfolio_report_pdf


@pytest.fixture
def wv25_db(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_wv25.db")
    monkeypatch.setattr(auth, "DB_PATH", db_file)
    monkeypatch.setattr(auth, "DB_DIR", str(tmp_path))
    auth.init_db()
    init_portfolio_db(db_file)

    conn = get_db_connection(db_file)
    conn.execute(
        "INSERT INTO users (id, email, full_name) VALUES (777, 'wv25_user@example.com', 'WV25 Test User')"
    )
    conn.commit()
    conn.close()

    return {"db_path": db_file, "user_id": 777}


def test_wv25_bug1_quantity_inclusion_and_buy_recommendation(wv25_db):
    """
    Bug #1: Verifies quantity is properly preserved in holding_weights/top_holdings,
    resulting in accurate per-share price calculation, positive upside (+20%),
    and BUY recommendation instead of erroneous -99.88% SELL classification.
    """
    db_path = wv25_db["db_path"]
    user_id = wv25_db["user_id"]

    # 1. Cash account: Rp 20,000,000 to keep stock weight at 20% (< 25% concentration limit)
    cash_acc = create_account(user_id, "BANK_DEPOSIT", "Bank Central Asia", db_path=db_path)
    update_cash_balance(cash_acc["id"], 20_000_000.0, db_path=db_path)

    # 2. Equity account: Buy 1,000 shares of QTYBUG @ Rp 5,000 (position value = Rp 5,000,000)
    eq_acc = create_account(user_id, "EQUITY_BROKER", "Mirae Asset", db_path=db_path)
    update_cash_balance(eq_acc["id"], 5_000_000.0, db_path=db_path)
    asset = get_or_create_asset("QTYBUG", "EQUITY", "PT Qty Bug Tbk", "IDR", db_path=db_path)

    process_transaction({
        "account_id": eq_acc["id"],
        "transaction_type": "BUY",
        "amount": 5_000_000.0,
        "asset_id": asset["id"],
        "quantity": 1000.0,
        "price": 5000.0
    }, db_path=db_path)

    # Mock enrich_equity_holding with realistic production intrinsic value = Rp 6,000 (Upside = +20.0%)
    def mock_enrich(h, live=True):
        h["intelligence"] = {
            "intrinsic_value": 6000.0,
            "smart_score": 80.0,
            "market_regime": "BULLISH",
            "sector": "Financials"
        }

    with patch("modules.advisor.portfolio_analyzer.enrich_equity_holding", side_effect=mock_enrich):
        analyzer_res = analyze_user_portfolio(user_id, db_path=db_path)
        recs_res = generate_portfolio_recommendations(user_id, db_path=db_path)

    # Check holding_weights / top_holdings has quantity
    top_holdings = analyzer_res.get("top_holdings", [])
    assert len(top_holdings) == 1
    h0 = top_holdings[0]
    assert h0["symbol"] == "QTYBUG"
    assert "quantity" in h0, "quantity key must be present in top_holdings"
    assert float(h0["quantity"]) == 1000.0

    # Check weighted_fair_value_upside_pct is +20.0% (not -99.88%)
    fv_upside = analyzer_res.get("track_a_metrics", {}).get("weighted_fair_value_upside_pct")
    assert fv_upside is not None
    assert round(fv_upside, 1) == 20.0

    # Check recommendations: QTYBUG MUST be BUY, not SELL
    buys = recs_res.get("buy_recommendations", [])
    sells = recs_res.get("sell_recommendations", [])
    
    assert any(b["symbol"] == "QTYBUG" for b in buys), f"Expected QTYBUG in buy recommendations, got buys: {buys}"
    assert not any(s["symbol"] == "QTYBUG" for s in sells), f"QTYBUG should NOT be in sell recommendations, got sells: {sells}"

    buy_item = next(b for b in buys if b["symbol"] == "QTYBUG")
    assert buy_item["action"] == "BUY"
    assert buy_item["confidence_score"] >= 80.0
    assert buy_item["fair_value_upside_pct"] == 20.0


def test_wv25_bug2_return_metrics_nonzero_and_no_importerror(wv25_db, caplog):
    """
    Bug #2: Verifies calculate_user_return_metrics is imported and called correctly,
    triggering no ImportError or warning in logs, and yielding non-zero TWR/XIRR for historical trades.
    """
    import logging
    db_path = wv25_db["db_path"]
    user_id = wv25_db["user_id"]

    acc = create_account(user_id, "EQUITY_BROKER", "Mandiri Sekuritas", db_path=db_path)

    # Backdated deposit 2024-01-01 of Rp 10,000,000
    process_transaction({
        "account_id": acc["id"],
        "transaction_type": "DEPOSIT",
        "amount": 10_000_000.0,
        "transaction_date": "2024-01-01"
    }, db_path=db_path)

    # Buy BBCA on 2024-01-01: 1000 shares @ 8000 (Rp 8.000.000)
    asset = get_or_create_asset("BBCA", "EQUITY", "Bank Central Asia", "IDR", db_path=db_path)
    process_transaction({
        "account_id": acc["id"],
        "transaction_type": "BUY",
        "amount": 8_000_000.0,
        "asset_id": asset["id"],
        "quantity": 1000.0,
        "price": 8000.0,
        "transaction_date": "2024-01-01"
    }, db_path=db_path)

    # Revalue BBCA to 10000 (Gain of Rp 2,000,000)
    update_asset_price(asset["id"], 10000.0, db_path=db_path)

    with caplog.at_level(logging.WARNING):
        analyzer_res = analyze_user_portfolio(user_id, db_path=db_path)

    # Verify no import error warning logged
    warning_records = [rec.message for rec in caplog.records if "cannot import name" in rec.message]
    assert len(warning_records) == 0, f"Unexpected ImportError logged: {warning_records}"

    ret_metrics = analyzer_res.get("return_metrics", {})
    assert ret_metrics["twr_pct"] > 0.0, f"Expected non-zero twr_pct, got {ret_metrics['twr_pct']}"
    assert ret_metrics["xirr_pct"] > 0.0, f"Expected non-zero xirr_pct, got {ret_metrics['xirr_pct']}"


def test_wv25_bug3_pdf_report_real_content_extracted(wv25_db, tmp_path):
    """
    Bug #3: Verifies export_portfolio_report_pdf writes structured text across multiple pages
    and that all major sections (Executive Summary, Allocations, AI Recommendations, Risk)
    are extractable as real text.
    """
    db_path = wv25_db["db_path"]
    user_id = wv25_db["user_id"]

    acc = create_account(user_id, "EQUITY_BROKER", "Indo Premier", db_path=db_path)
    update_cash_balance(acc["id"], 25_000_000.0, db_path=db_path)

    pdf_path = str(tmp_path / "wv25_test_report.pdf")
    out_path = export_portfolio_report_pdf(user_id, output_path=pdf_path, db_path=db_path)

    assert os.path.exists(out_path)
    assert os.path.getsize(out_path) > 500

    reader = PdfReader(out_path)
    assert len(reader.pages) >= 2, f"Expected multi-page PDF, got {len(reader.pages)} pages"

    full_text = "".join(page.extract_text() or "" for page in reader.pages)
    assert "AI PORTFOLIO ADVISOR REPORT" in full_text
    assert "1. EXECUTIVE SUMMARY" in full_text
    assert "2. ASSET ALLOCATION" in full_text
    assert "5. AI RECOMMENDATIONS" in full_text
    assert "6. RISK ALERTS" in full_text
    assert "DISCLAIMER" in full_text
    assert f"User ID   : {user_id}" in full_text
    assert "Rp 25,000,000.00" in full_text
