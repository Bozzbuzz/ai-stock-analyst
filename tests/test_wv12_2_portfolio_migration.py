"""
Unit & Integration Tests for Task W-V12.2 (Portfolio Migration & Unified W-V10 System)
Tests:
1. Legacy portfolio migration integrity & idempotency.
2. Exact numeric accuracy for modal, current value, and PnL calculations.
3. BUY transaction flow via W-V10 engine.
4. Partial and full SELL transaction flows with cost basis reduction and realized PnL.
5. Cross-platform data consistency between Portfolio (/portfolio), AI Advisor (/advisor), and Risk (/risk).
"""

import os
import sys
import json
import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
from database.db import get_db_connection, init_portfolio_db
from modules.portfolio_core.account import create_account, get_user_accounts, get_account_by_id
from modules.portfolio_core.asset import get_or_create_asset, update_asset_price
from modules.transactions.models import record_transaction, get_account_transactions
from modules.portfolio_core.holdings_engine import update_account_holdings, get_account_holdings
from modules.portfolio_core.pnl_engine import calculate_user_portfolio_summary, calculate_account_pnl
from modules.portfolio_core.equity_enricher import enrich_holdings_list
from modules.advisor.portfolio_analyzer import analyze_user_portfolio
from modules.risk_management.var_engine import calculate_portfolio_var
from modules.portfolio_core.migration import migrate_legacy_portfolio


@pytest.fixture(autouse=True)
def setup_test_environment(tmp_path, monkeypatch):
    """Initializes a fresh isolated SQLite database for each test."""
    db_file = tmp_path / "test_portfolio_migration.db"
    init_portfolio_db(db_path=str(db_file))
    
    # Create sample user in users table
    conn = get_db_connection(db_path=str(db_file))
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            full_name TEXT
        )
    """)
    cursor.execute("INSERT OR REPLACE INTO users (id, email, full_name) VALUES (1, 'investor@alphaintell.ai', 'Alpha Investor')")
    conn.commit()
    conn.close()

    return str(db_file)


def test_w12_2_1_legacy_migration_data_integrity(setup_test_environment, tmp_path):
    db_path = setup_test_environment

    legacy_json_content = {
        "rdn_balance": 25000000.0,
        "rdn_accounts": [{"name": "BCA RDN", "balance": 25000000.0}],
        "forex_usd": 5000.0,
        "forex_buy_date": "2025-02-15",
        "deposits": [{"bank": "Bank BCA", "apy": 4.5, "value": 50000000.0, "buy_date": "2025-03-01"}],
        "bonds": [{"name": "SBN012", "coupon_rate": 6.35, "value": 100000000.0, "buy_date": "2024-10-15"}],
        "stocks": [
            {"ticker": "BBCA", "shares": 1000.0, "avg_price": 8500.0, "buy_date": "2025-05-10"},
            {"ticker": "BBRI", "shares": 2000.0, "avg_price": 4300.0, "buy_date": "2025-06-20"}
        ],
        "crypto": [
            {"coin": "BTC", "amount": 0.05, "avg_price": 950000000.0, "buy_date": "2025-01-10"}
        ]
    }
    sample_json = tmp_path / "sample_portfolio.json"
    sample_json.write_text(json.dumps(legacy_json_content), encoding="utf-8")

    # Run migration first time
    res1 = migrate_legacy_portfolio(json_path=str(sample_json), db_path=db_path, target_user_id=1)
    assert res1["status"] == "SUCCESS"
    assert res1["results"][1]["transactions_created"] == 6  # 2 stocks + 1 bond + 1 deposit + 1 forex + 1 crypto

    # Verify accounts and holdings exist
    summary = calculate_user_portfolio_summary(1, db_path=db_path)
    assert summary["user_id"] == 1
    assert summary["total_cash"] == 25000000.0  # RDN Cash balance
    assert len(summary["all_holdings"]) == 6

    # Test Idempotency: Second migration pass must create 0 new transactions
    res2 = migrate_legacy_portfolio(json_path=str(sample_json), db_path=db_path, target_user_id=1)
    assert res2["status"] == "SUCCESS"
    assert res2["results"][1]["transactions_created"] == 0


def test_w12_2_2_portfolio_v10_pnl_numeric_accuracy(setup_test_environment):
    """
    Validates that modal investasi, total value, and PnL match exact manual arithmetic.
    Example:
      - BBCA: 1000 shares @ avg 8,500 (Cost = 8,500,000). Current price = 9,000 (Value = 9,000,000).
        PnL = +500,000 (+5.88%)
      - BBRI: 2000 shares @ avg 4,300 (Cost = 8,600,000). Current price = 4,000 (Value = 8,000,000).
        PnL = -600,000 (-6.98%)
      Total Cost = 17,100,000
      Total Value = 17,000,000
      Total Unrealized PnL = -100,000 (-0.58%)
    """
    db_path = setup_test_environment
    acc = create_account(1, "EQUITY_BROKER", "BCA Sekuritas Test", db_path=db_path)

    asset1 = get_or_create_asset("BBCA.JK", asset_class="EQUITY", name="Bank Central Asia", db_path=db_path)
    asset2 = get_or_create_asset("BBRI.JK", asset_class="EQUITY", name="Bank Rakyat Indonesia", db_path=db_path)

    record_transaction(acc["id"], "BUY", asset_id=asset1["id"], quantity=1000.0, price=8500.0, db_path=db_path)
    record_transaction(acc["id"], "BUY", asset_id=asset2["id"], quantity=2000.0, price=4300.0, db_path=db_path)

    # Set market prices
    update_asset_price(asset1["id"], 9000.0, db_path=db_path)
    update_asset_price(asset2["id"], 4000.0, db_path=db_path)

    update_account_holdings(acc["id"], db_path=db_path)
    pnl = calculate_account_pnl(acc["id"], db_path=db_path)

    # Exact numeric assertions
    assert pnl["total_cost_basis"] == 17100000.0
    assert pnl["total_holdings_value"] == 17000000.0
    assert pnl["total_unrealized_pnl"] == -100000.0
    assert pnl["unrealized_pnl_pct"] == round((-100000.0 / 17100000.0) * 100, 2)  # -0.58%


def test_w12_2_3_buy_transaction_flow(setup_test_environment):
    db_path = setup_test_environment
    acc = create_account(1, "EQUITY_BROKER", "BCA Sekuritas", db_path=db_path)
    asset = get_or_create_asset("TLKM.JK", asset_class="EQUITY", name="Telkom Indonesia", db_path=db_path)

    # BUY 500 shares @ 3000
    record_transaction(acc["id"], "BUY", asset_id=asset["id"], quantity=500.0, price=3000.0, db_path=db_path)
    update_asset_price(asset["id"], 3200.0, db_path=db_path)
    update_account_holdings(acc["id"], db_path=db_path)

    holdings = get_account_holdings(acc["id"], db_path=db_path)
    assert len(holdings) == 1
    h = holdings[0]
    assert h["symbol"] == "TLKM.JK"
    assert h["quantity"] == 500.0
    assert h["average_cost"] == 3000.0
    assert h["total_cost_basis"] == 1500000.0
    assert h["current_value"] == 1600000.0
    assert h["unrealized_pnl"] == 100000.0


def test_w12_2_4_partial_and_full_sell_flow(setup_test_environment):
    db_path = setup_test_environment
    acc = create_account(1, "EQUITY_BROKER", "BCA Sekuritas", db_path=db_path)
    asset = get_or_create_asset("ASII.JK", asset_class="EQUITY", name="Astra International", db_path=db_path)

    # Initial BUY: 1000 shares @ 5000
    record_transaction(acc["id"], "BUY", asset_id=asset["id"], quantity=1000.0, price=5000.0, db_path=db_path)
    update_account_holdings(acc["id"], db_path=db_path)

    # 1. Partial SELL: 400 shares @ 5500 (Proceeds = 2,200,000, Cost = 2,000,000, Realized PnL = +200,000)
    record_transaction(acc["id"], "SELL", asset_id=asset["id"], quantity=400.0, price=5500.0, db_path=db_path)
    update_asset_price(asset["id"], 5500.0, db_path=db_path)
    update_account_holdings(acc["id"], db_path=db_path)

    holdings = get_account_holdings(acc["id"], db_path=db_path)
    assert len(holdings) == 1
    h = holdings[0]
    assert h["quantity"] == 600.0  # Remaining 600
    assert h["total_cost_basis"] == 3000000.0
    assert h["realized_pnl"] == 200000.0

    # 2. Full SELL: remaining 600 shares @ 6000 (Proceeds = 3,600,000, Cost = 3,000,000, Additional Realized = +600,000)
    record_transaction(acc["id"], "SELL", asset_id=asset["id"], quantity=600.0, price=6000.0, db_path=db_path)
    update_account_holdings(acc["id"], db_path=db_path)

    holdings_after = get_account_holdings(acc["id"], db_path=db_path)
    assert len(holdings_after) == 1
    assert holdings_after[0]["quantity"] == 0.0  # Position closed (0 quantity)
    assert holdings_after[0]["realized_pnl"] == 800000.0  # Total realized PnL (+200k + +600k)


def test_w12_2_5_cross_feature_data_consistency(setup_test_environment):
    """
    Ensures single source of truth across /portfolio, /advisor, and /risk.
    Total portfolio value and holdings must match across all 3 modules.
    """
    db_path = setup_test_environment
    acc = create_account(1, "EQUITY_BROKER", "BCA Sekuritas", db_path=db_path)
    asset1 = get_or_create_asset("BBCA.JK", asset_class="EQUITY", name="Bank BCA", db_path=db_path)
    asset2 = get_or_create_asset("TLKM.JK", asset_class="EQUITY", name="Telkom", db_path=db_path)

    record_transaction(acc["id"], "BUY", asset_id=asset1["id"], quantity=1000.0, price=8500.0, db_path=db_path)
    record_transaction(acc["id"], "BUY", asset_id=asset2["id"], quantity=1000.0, price=3000.0, db_path=db_path)
    update_asset_price(asset1["id"], 8500.0, db_path=db_path)
    update_asset_price(asset2["id"], 3000.0, db_path=db_path)
    update_account_holdings(acc["id"], db_path=db_path)

    # 1. Portfolio Core Summary
    summary = calculate_user_portfolio_summary(1, db_path=db_path)
    expected_total_val = 11500000.0  # (1000*8500) + (1000*3000)
    assert summary["total_portfolio_value"] == expected_total_val

    # 2. AI Advisor Analysis
    advisor_analysis = analyze_user_portfolio(1, db_path=db_path)
    assert advisor_analysis["total_portfolio_value"] == expected_total_val
    assert advisor_analysis["holdings_count"] == 2
    assert len(advisor_analysis["top_holdings"]) == 2

    # 3. Risk Management Engine
    risk_var = calculate_portfolio_var(1, db_path=db_path)
    assert risk_var["portfolio_value"] == expected_total_val
