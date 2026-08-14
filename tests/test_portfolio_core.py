"""
Unit Tests for W-V10 Portfolio Core (Wealth Platform)
Tests Tasks W10-1 through W10-10 with exact numeric assertions.
"""

import os
import sys
import pytest
import sqlite3

# Ensure root directory in sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.db import init_portfolio_db, get_db_connection
from modules.portfolio_core.account import create_account, get_user_accounts, get_account_by_id, update_cash_balance
from modules.portfolio_core.asset import get_or_create_asset, update_asset_price, get_latest_asset_price
from modules.transactions.models import record_transaction, get_account_transactions
from modules.portfolio_core.holdings_engine import update_account_holdings
from modules.portfolio_core.cost_basis import calculate_cost_basis_fifo, calculate_cost_basis_average
from modules.portfolio_core.pnl_engine import calculate_account_pnl, calculate_user_portfolio_summary
from modules.portfolio_core.snapshot_engine import create_portfolio_snapshot, get_portfolio_snapshots
from modules.portfolio_core.equity_enricher import enrich_equity_holding, enrich_holdings_list


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    """Creates a temporary test database file."""
    db_file = str(tmp_path / "test_portfolio.db")
    from modules import auth
    monkeypatch.setattr(auth, "DB_PATH", db_file)
    monkeypatch.setattr(auth, "DB_DIR", str(tmp_path))
    auth.init_db()
    init_portfolio_db(db_file)
    
    # Create test user in users table
    conn = get_db_connection(db_file)
    conn.execute(
        "INSERT INTO users (id, email, full_name) VALUES (1, 'user1@example.com', 'User One'), (2, 'user2@example.com', 'User Two')"
    )
    conn.commit()
    conn.close()
    
    return db_file


def test_task_w10_1_schema_foundation(temp_db):
    """Task W10-1: Verifies all core portfolio tables exist."""
    conn = get_db_connection(temp_db)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = [r["name"] for r in cursor.fetchall()]
    conn.close()

    expected_tables = ["accounts", "assets", "asset_prices", "transactions", "holdings", "cash_balances", "portfolio_snapshots"]
    for t in expected_tables:
        assert t in tables


def test_task_w10_2_account_model(temp_db):
    """Task W10-2: User can own multiple accounts across different institutions."""
    acc1 = create_account(user_id=1, account_type="EQUITY_BROKER", institution_name="BCA Sekuritas", db_path=temp_db)
    acc2 = create_account(user_id=1, account_type="CRYPTO_EXCHANGE", institution_name="Binance", currency="USD", db_path=temp_db)
    
    user1_accs = get_user_accounts(1, db_path=temp_db)
    assert len(user1_accs) == 2
    assert user1_accs[0]["institution_name"] == "BCA Sekuritas"
    assert user1_accs[1]["institution_name"] == "Binance"

    # User 2 isolation check
    user2_accs = get_user_accounts(2, db_path=temp_db)
    assert len(user2_accs) == 0


def test_task_w10_3_asset_and_price_model(temp_db):
    """Task W10-3: Asset symbol uniqueness across accounts and price recorder."""
    a1 = get_or_create_asset("BBRI.JK", asset_class="EQUITY", name="Bank Rakyat Indonesia", db_path=temp_db)
    a2 = get_or_create_asset("BBRI.JK", asset_class="EQUITY", name="Bank Rakyat Indonesia", db_path=temp_db)
    assert a1["id"] == a2["id"]  # Symbol uniqueness guaranteed

    update_asset_price(a1["id"], 3120.0, db_path=temp_db)
    update_asset_price(a1["id"], 3150.0, db_path=temp_db)
    latest = get_latest_asset_price(a1["id"], db_path=temp_db)
    assert latest == 3150.0


def test_task_w10_4_transaction_model_11_types(temp_db):
    """Task W10-4: Supports all 11 universal transaction types."""
    acc = create_account(1, "EQUITY_BROKER", "Mandiri Sekuritas", db_path=temp_db)
    asset = get_or_create_asset("BMRI.JK", "EQUITY", "Bank Mandiri", db_path=temp_db)

    tx_types = ["BUY", "SELL", "DIVIDEND", "INTEREST", "DEPOSIT", "WITHDRAWAL", "FEE", "TAX", "TRANSFER", "SPLIT", "BONUS"]
    for t_type in tx_types:
        tx = record_transaction(
            account_id=acc["id"],
            transaction_type=t_type,
            asset_id=asset["id"] if t_type not in ["DEPOSIT", "WITHDRAWAL"] else None,
            quantity=100.0 if t_type in ["BUY", "SELL", "SPLIT", "BONUS"] else 0.0,
            price=4170.0 if t_type in ["BUY", "SELL"] else 0.0,
            amount=417000.0 if t_type in ["BUY", "SELL", "DEPOSIT", "DIVIDEND"] else 0.0,
            db_path=temp_db
        )
        assert tx["transaction_type"] == t_type

    all_txs = get_account_transactions(acc["id"], db_path=temp_db)
    assert len(all_txs) == len(tx_types)


def test_task_w10_5_and_w10_6_cost_basis_fifo_and_average():
    """
    Tasks W10-5 & W10-6: Exact numerical verification of FIFO vs Average Cost basis.
    Scenario:
    - Buy 100 shares @ Rp 100
    - Buy 100 shares @ Rp 120
    - Sell 50 shares @ Rp 150
    """
    transactions = [
        {"transaction_type": "BUY", "quantity": 100, "price": 100, "fee": 0},
        {"transaction_type": "BUY", "quantity": 100, "price": 120, "fee": 0},
        {"transaction_type": "SELL", "quantity": 50, "price": 150, "fee": 0}
    ]

    # 1. FIFO Calculation:
    # First 50 sold come from Lot 1 (100 @ 100).
    # Cost of 50 sold = 50 * 100 = 5,000.
    # Realized P&L = 50 * 150 - 5,000 = 7,500 - 5,000 = 2,500.
    # Remaining inventory: 50 @ 100 (Lot 1) + 100 @ 120 (Lot 2) = 5,000 + 12,000 = 17,000.
    # Remaining quantity = 150.
    qty_fifo, cost_fifo, realized_fifo = calculate_cost_basis_fifo(transactions)
    assert qty_fifo == 150.0
    assert cost_fifo == 17000.0
    assert realized_fifo == 2500.0

    # 2. Average Cost Calculation:
    # Total before sell: 200 shares @ Total Cost 22,000 -> Avg Price = 110.
    # Cost of 50 sold = 50 * 110 = 5,500.
    # Realized P&L = 50 * 150 - 5,500 = 7,500 - 5,500 = 2,000.
    # Remaining inventory: 150 shares @ Avg 110 = 16,500 cost basis.
    qty_avg, cost_avg, realized_avg = calculate_cost_basis_average(transactions)
    assert qty_avg == 150.0
    assert cost_avg == 16500.0
    assert realized_avg == 2000.0


def test_task_w10_7_realized_and_unrealized_pnl(temp_db):
    """Task W10-7: Realized & Unrealized P&L Engine calculation."""
    acc = create_account(1, "EQUITY_BROKER", "Stockbit", db_path=temp_db)
    asset = get_or_create_asset("ADRO.JK", "EQUITY", "Adaro Energy", db_path=temp_db)

    # Buy 100 @ 2000, Buy 100 @ 2400 -> Total 200 @ avg 2200 = 440,000 cost basis
    record_transaction(acc["id"], "BUY", asset["id"], quantity=100, price=2000, amount=200000, db_path=temp_db)
    record_transaction(acc["id"], "BUY", asset["id"], quantity=100, price=2400, amount=240000, db_path=temp_db)
    
    # Sell 50 @ 3000
    record_transaction(acc["id"], "SELL", asset["id"], quantity=50, price=3000, amount=150000, db_path=temp_db)
    
    # Latest Market Price is 2500
    update_asset_price(asset["id"], 2500.0, db_path=temp_db)

    pnl_summary = calculate_account_pnl(acc["id"], cost_method="AVERAGE", db_path=temp_db)
    
    # Remaining 150 shares @ avg 2200 = 330,000 cost basis
    # Current value @ 2500 = 150 * 2500 = 375,000
    # Unrealized P&L = 375,000 - 330,000 = +45,000
    # Realized P&L = 50 * (3000 - 2200) = +40,000
    assert pnl_summary["total_cost_basis"] == 330000.0
    assert pnl_summary["total_holdings_value"] == 375000.0
    assert pnl_summary["total_unrealized_pnl"] == 45000.0
    assert pnl_summary["total_realized_pnl"] == 40000.0


def test_task_w10_8_portfolio_snapshot_engine(temp_db):
    """Task W10-8: Creates periodic snapshots recording total value changes."""
    acc = create_account(1, "EQUITY_BROKER", "IPOT Sekuritas", db_path=temp_db)
    asset = get_or_create_asset("TLKM.JK", "EQUITY", "Telkom Indonesia", db_path=temp_db)
    
    record_transaction(acc["id"], "BUY", asset["id"], quantity=100, price=3000, amount=300000, db_path=temp_db)
    update_asset_price(asset["id"], 3000.0, db_path=temp_db)
    update_account_holdings(acc["id"], db_path=temp_db)
    
    snap1 = create_portfolio_snapshot(1, account_id=acc["id"], db_path=temp_db)
    assert snap1["total_value"] == 300000.0

    # Market price surges to 3500
    update_asset_price(asset["id"], 3500.0, db_path=temp_db)
    update_account_holdings(acc["id"], db_path=temp_db)
    
    snap2 = create_portfolio_snapshot(1, account_id=acc["id"], db_path=temp_db)
    assert snap2["total_value"] == 350000.0

    history = get_portfolio_snapshots(1, account_id=acc["id"], db_path=temp_db)
    assert len(history) == 2


def test_task_w10_10_equity_enricher_convergence():
    """Task W10-10: Merges Track A Stock Intelligence into Track B holding with real dynamic scores per ticker."""
    holding_bbri = enrich_equity_holding({"symbol": "BBRI.JK", "asset_class": "EQUITY"})
    holding_goto = enrich_equity_holding({"symbol": "GOTO.JK", "asset_class": "EQUITY"})

    intel_bbri = holding_bbri.get("intelligence")
    intel_goto = holding_goto.get("intelligence")

    assert intel_bbri is not None
    assert intel_goto is not None
    
    # Verify that real calculations produce DIFFERENT scores per ticker (not static 75 fallback)
    assert intel_bbri["smart_score"] != intel_goto["smart_score"]
    assert intel_bbri["smart_score"] != 75.0 or intel_goto["smart_score"] != 75.0
    assert intel_bbri["valuation_status"] != intel_goto["valuation_status"]

    # Non-equity asset returns null intelligence without crashing
    crypto_holding = {
        "symbol": "BTC-USD",
        "asset_class": "CRYPTO",
        "quantity": 1.5,
        "current_price": 60000.0
    }
    enriched_crypto = enrich_equity_holding(crypto_holding)
    assert enriched_crypto["intelligence"] is None


def test_task_w10_9_api_endpoints_and_idor_protection(temp_db, monkeypatch):
    """Task W10-9: Tests W-V10 API endpoints and verifies IDOR security protection."""
    import database.db
    monkeypatch.setattr(database.db, "DB_PATH", temp_db)

    from web_app import app
    client = app.test_client()

    # User 1 & User 2 accounts
    acc_user1 = create_account(user_id=1, account_type="EQUITY_BROKER", institution_name="User1 BCA Sekuritas", db_path=temp_db)
    acc_user2 = create_account(user_id=2, account_type="EQUITY_BROKER", institution_name="User2 Mandiri Sekuritas", db_path=temp_db)

    # 1. Test Logged In User 1 Overview
    with client.session_transaction() as sess:
        sess['user_id'] = 1
        sess['email'] = 'user1@example.com'

    res_overview = client.get('/api/portfolio/v10/overview')
    assert res_overview.status_code == 200
    data_overview = res_overview.get_json()
    assert data_overview["user_id"] == 1
    assert data_overview["accounts_count"] == 1

    # 2. Test IDOR Protection: User 1 attempts to add transaction to User 2's account (acc_user2)
    idor_payload = {
        "account_id": acc_user2["id"],  # Account belonging to User 2
        "transaction_type": "BUY",
        "symbol": "BBCA.JK",
        "quantity": 100,
        "price": 10000
    }
    res_idor = client.post('/api/portfolio/v10/transactions/add', json=idor_payload)
    # Must be rejected with HTTP 403 Forbidden!
    assert res_idor.status_code == 403
    assert "Akses ditolak" in res_idor.get_json()["error"]

    # 3. Test Authorized Transaction for User 1's own account (acc_user1)
    valid_payload = {
        "account_id": acc_user1["id"],
        "transaction_type": "BUY",
        "symbol": "BBRI.JK",
        "quantity": 100,
        "price": 3100
    }
    res_valid = client.post('/api/portfolio/v10/transactions/add', json=valid_payload)
    assert res_valid.status_code == 200
    assert res_valid.get_json()["success"] is True

    # 4. Test Holdings Endpoint for User 1
    res_holdings = client.get('/api/portfolio/v10/holdings')
    assert res_holdings.status_code == 200
    data_holdings = res_holdings.get_json()
    assert data_holdings["count"] == 1
    assert data_holdings["holdings"][0]["symbol"] == "BBRI.JK"
    assert "intelligence" in data_holdings["holdings"][0]

