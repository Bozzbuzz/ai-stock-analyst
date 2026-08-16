"""
Unit and Integration Tests for W-V11 Multi-Account & Data Ingestion Engine
Tests multi-account architecture, CSV/Excel/PDF importers with preview-before-commit,
and API ingestion framework.
File: tests/test_wv11_multi_account_import.py
"""

import os
import io
import pytest
import tempfile
import openpyxl
from pypdf import PdfWriter

from database.db import init_portfolio_db, get_db_connection
from modules import auth
from modules.portfolio_core.account import (
    create_account,
    get_user_accounts,
    get_account_by_id,
    update_cash_balance,
    update_account_sync
)
from modules.portfolio_core.asset import get_or_create_asset
from modules.portfolio_core.holdings_engine import get_account_holdings
from data.ingestion.csv.importer import parse_csv_for_preview, commit_csv_transactions
from data.ingestion.excel.importer import parse_excel_for_preview, commit_excel_transactions
from data.ingestion.pdf.parser import parse_pdf_statement_for_preview, commit_pdf_transactions
from data.ingestion.api.mock_provider import MockBrokerProvider


@pytest.fixture
def test_db(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_w11.db")
    monkeypatch.setattr(auth, "DB_PATH", db_file)
    monkeypatch.setattr(auth, "DB_DIR", str(tmp_path))
    auth.init_db()
    init_portfolio_db(db_file)

    conn = get_db_connection(db_file)
    conn.execute(
        "INSERT INTO users (id, email, full_name) VALUES (1, 'multiacc@example.com', 'Multi Account User')"
    )
    conn.commit()
    conn.close()

    return {"db_path": db_file, "user_id": 1}


def test_w11_1_multi_account_5_types(test_db):
    """
    Task W11-1: Verifies 1 user can own 5 distinct accounts across multiple financial institution types.
    """
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]

    acc_bca_sec = create_account(user_id, "EQUITY_BROKER", "BCA Sekuritas", account_number="SEC-BCA-001", db_path=db_path)
    acc_mandiri = create_account(user_id, "EQUITY_BROKER", "Mandiri Sekuritas", account_number="SEC-MAN-002", db_path=db_path)
    acc_crypto = create_account(user_id, "CRYPTO_EXCHANGE", "Indodax", account_number="CRYPTO-IDX-003", currency="IDR", db_path=db_path)
    acc_bank = create_account(user_id, "BANK_DEPOSIT", "BCA Deposito", account_number="DEP-BCA-004", db_path=db_path)
    acc_gold = create_account(user_id, "PHYSICAL_ASSET", "Antam Gold Brankas", account_number="GOLD-ANT-005", db_path=db_path)

    accounts = get_user_accounts(user_id, db_path=db_path)
    assert len(accounts) == 5

    # Check sync timestamp updater
    sync_ok = update_account_sync(acc_bca_sec["id"], last_synced_at="2026-08-16 11:00:00", db_path=db_path)
    assert sync_ok is True
    acc_updated = get_account_by_id(acc_bca_sec["id"], db_path=db_path)
    assert acc_updated["last_synced_at"] == "2026-08-16 11:00:00"
    assert acc_updated["account_number"] == "SEC-BCA-001"


def test_w11_2_csv_import_preview_and_commit(test_db):
    """
    Task W11-2: Imports CSV trade statement with preview-before-commit and executes via Transaction Engine.
    """
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]
    acc = create_account(user_id, "EQUITY_BROKER", "Stockbit", db_path=db_path)
    acc_id = acc["id"]
    update_cash_balance(acc_id, 50_000_000.0, db_path=db_path)

    csv_content = """date,type,symbol,quantity,price,amount,fee,tax,notes
2026-08-01,BUY,BBCA,1000,9000,9000000,15000,0,Order #101
2026-08-05,BUY,BBRI,2000,4500,9000000,15000,0,Order #102
2026-08-10,DIVIDEND,BBCA,1000,150,150000,0,15000,Dividend BBCA
2026-08-12,SELL,BBCA,500,9800,4900000,10000,0,Order #103
"""

    # 1. Preview step
    preview = parse_csv_for_preview(csv_content, profile_name="GENERIC")
    assert preview["status"] == "SUCCESS"
    assert preview["total_rows"] == 4
    assert preview["valid_rows_count"] == 4
    assert preview["invalid_rows_count"] == 0

    # 2. Commit step
    commit_res = commit_csv_transactions(acc_id, preview, db_path=db_path)
    assert commit_res["status"] == "COMPLETED"
    assert commit_res["successful"] == 4
    assert commit_res["failed"] == 0

    # 3. Verify resulting holdings
    holdings = get_account_holdings(acc_id, db_path=db_path)
    assert len(holdings) == 2
    sym_map = {h["symbol"]: h for h in holdings}
    assert "BBCA.JK" in sym_map
    assert "BBRI.JK" in sym_map
    assert sym_map["BBCA.JK"]["quantity"] == 500.0
    assert sym_map["BBRI.JK"]["quantity"] == 2000.0


def test_w11_3_excel_import_preview_and_commit(test_db):
    """
    Task W11-3: Parses trade statement from Excel workbook and commits through unified engine.
    """
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]
    acc = create_account(user_id, "EQUITY_BROKER", "Mirae Asset", db_path=db_path)
    acc_id = acc["id"]
    update_cash_balance(acc_id, 30_000_000.0, db_path=db_path)

    # Generate in-memory Excel workbook
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "TradeHistory"
    ws.append(["Trade Date", "B/S", "Stock Code", "Shares", "Price", "Gross Amount", "Broker Fee", "VAT", "Remarks"])
    ws.append(["2026-08-01", "BUY", "TLKM", 1000, 3000, 3000000, 5000, 0, "Mandiri Buy"])
    ws.append(["2026-08-05", "BUY", "ASII", 500, 5000, 2500000, 5000, 0, "Mandiri Buy ASII"])

    excel_buf = io.BytesIO()
    wb.save(excel_buf)
    excel_bytes = excel_buf.getvalue()

    preview = parse_excel_for_preview(excel_bytes, profile_name="MANDIRI_SEKURITAS")
    assert preview["status"] == "SUCCESS"
    assert preview["valid_rows_count"] == 2

    commit_res = commit_excel_transactions(acc_id, preview, db_path=db_path)
    assert commit_res["successful"] == 2

    holdings = get_account_holdings(acc_id, db_path=db_path)
    assert len(holdings) == 2
    sym_map = {h["symbol"]: h for h in holdings}
    assert "TLKM.JK" in sym_map
    assert "ASII.JK" in sym_map


def test_w11_4_pdf_statement_parser_and_review(test_db):
    """
    Task W11-4: Parses PDF text trade statements with confidence scoring and manual review requirement.
    """
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]
    acc = create_account(user_id, "EQUITY_BROKER", "Indo Premier", db_path=db_path)
    acc_id = acc["id"]
    update_cash_balance(acc_id, 20_000_000.0, db_path=db_path)

    # In-memory PDF creation using pypdf writer with a text page
    # Since pypdf PdfWriter cannot directly render fonts without graphics streams,
    # we test the parser against formatted PDF text streams or PDF files.
    # We construct a mock text buffer that PdfReader can extract or test parser directly.
    sample_pdf_text = """
    PT INDO PREMIER SEKURITAS - TRADE CONFIRMATION
    Client: Investor One (Account: IPOT-12345)
    
    2026-08-01 BUY BBCA.JK 500 9200 4600000 7500
    2026-08-05 BUY BMRI.JK 1000 6800 6800000 10000
    Total Trades: 2
    """

    # Test parser directly with text stream simulation
    import data.ingestion.pdf.parser as pdf_module
    
    # Mock extract_text_from_pdf for isolated deterministic test
    def mock_extract(source):
        return sample_pdf_text

    orig_extract = pdf_module.extract_text_from_pdf
    pdf_module.extract_text_from_pdf = mock_extract

    try:
        preview = parse_pdf_statement_for_preview(b"%PDF-1.4...", institution_hint="IPOT")
        assert preview["status"] == "SUCCESS"
        assert preview["manual_review_required"] is True
        assert preview["candidates_found"] == 2
        assert preview["high_confidence_count"] == 2

        # Commit approved candidates
        commit_res = commit_pdf_transactions(acc_id, preview["candidates"], db_path=db_path)
        assert commit_res["successful"] == 2

        holdings = get_account_holdings(acc_id, db_path=db_path)
        assert len(holdings) == 2
    finally:
        pdf_module.extract_text_from_pdf = orig_extract


def test_w11_5_api_ingestion_framework(test_db):
    """
    Task W11-5: Validates BaseAPIProvider interface and MockBrokerProvider sync without live connectivity.
    """
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]
    acc = create_account(user_id, "EQUITY_BROKER", "Mock Mandiri Sekuritas", db_path=db_path)
    acc_id = acc["id"]

    provider = MockBrokerProvider()
    assert provider.provider_name == "MockSekuritasAPI"
    assert provider.is_connected is False

    # Connect with valid credentials
    conn_ok = provider.connect({"api_key": "MOCK_SECRET_KEY_12345"})
    assert conn_ok is True
    assert provider.is_connected is True

    # Fetch accounts & balances
    accounts = provider.fetch_accounts()
    assert len(accounts) == 1
    assert accounts[0]["account_identifier"] == "ACC-MOCK-8888"

    balances = provider.fetch_balances("ACC-MOCK-8888")
    assert balances["cash_balance"] == 18_635_000.0

    # Sync transactions into local account
    sync_res = provider.sync_to_account(local_account_id=acc_id, account_identifier="ACC-MOCK-8888", db_path=db_path)
    assert sync_res["status"] == "COMPLETED"
    assert sync_res["total_fetched"] == 3
    assert sync_res["synced_count"] == 3
    assert sync_res["failed_count"] == 0

    # Verify updated holdings & sync timestamp
    holdings = get_account_holdings(acc_id, db_path=db_path)
    assert len(holdings) == 1
    assert holdings[0]["symbol"] == "BMRI.JK"
    assert holdings[0]["quantity"] == 1000.0

    acc_db = get_account_by_id(acc_id, db_path=db_path)
    assert acc_db["last_synced_at"] is not None
