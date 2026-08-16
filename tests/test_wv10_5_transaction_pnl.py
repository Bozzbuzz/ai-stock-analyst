"""
Unit and Integration Tests for W-V10.5 Transaction & P&L Engine
Validates all 11 transaction types, corporate actions, switchable cost basis,
total return, multi-period dashboard metrics, and benchmark analysis.
File: tests/test_wv10_5_transaction_pnl.py
"""

import os
import pytest
import tempfile
import sqlite3

from database.db import init_portfolio_db, get_db_connection
from modules import auth
from modules.portfolio_core.account import create_account, get_account_by_id, update_cash_balance
from modules.portfolio_core.asset import get_or_create_asset
from modules.portfolio_core.holdings_engine import get_account_holdings
from modules.transactions.engine import process_transaction
from modules.transactions.corporate_actions import (
    process_stock_split,
    process_reverse_split,
    process_bonus_shares,
    process_cash_dividend,
    process_stock_dividend,
    process_right_issue
)
from modules.portfolio_core.cost_basis import calculate_cost_basis_fifo, calculate_cost_basis_average
from modules.performance.total_return import calculate_account_total_return, calculate_user_total_return
from modules.performance.dashboard_data import get_performance_dashboard
from modules.performance.benchmark import compare_portfolio_vs_benchmark, compare_holdings_vs_benchmark


@pytest.fixture
def test_db(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_w10_5.db")
    monkeypatch.setattr(auth, "DB_PATH", db_file)
    monkeypatch.setattr(auth, "DB_DIR", str(tmp_path))
    auth.init_db()
    init_portfolio_db(db_file)
    
    # Create test users in database
    conn = get_db_connection(db_file)
    conn.execute(
        "INSERT INTO users (id, email, full_name) VALUES (1, 'investor1@example.com', 'Investor One'), (2, 'investor2@example.com', 'Investor Two')"
    )
    conn.commit()
    conn.close()
    
    # Create test assets
    a_bbca = get_or_create_asset("BBCA.JK", "EQUITY", "Bank Central Asia", db_path=db_file)
    a_bbri = get_or_create_asset("BBRI.JK", "EQUITY", "Bank Rakyat Indonesia", db_path=db_file)
    
    return {
        "db_path": db_file,
        "user_id": 1,
        "other_user_id": 2,
        "asset_bbca": a_bbca["id"],
        "asset_bbri": a_bbri["id"]
    }


def test_w10_5_1_all_11_transaction_types(test_db):
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]
    other_user_id = test_db["other_user_id"]
    asset_id = test_db["asset_bbca"]

    acc1 = create_account(user_id, "EQUITY_BROKER", "Mandiri Sekuritas", db_path=db_path)
    acc2 = create_account(user_id, "BANK_DEPOSIT", "BCA Savings", db_path=db_path)
    acc_other = create_account(other_user_id, "EQUITY_BROKER", "Mirae Asset", db_path=db_path)
    acc1_id = acc1["id"]
    acc2_id = acc2["id"]

    # 1. DEPOSIT
    res_dep = process_transaction({
        "account_id": acc1_id,
        "transaction_type": "DEPOSIT",
        "amount": 100_000_000.0,
        "fee": 5_000.0
    }, db_path=db_path)
    assert res_dep["status"] == "SUCCESS"
    assert res_dep["new_cash_balance"] == 99_995_000.0

    # 2. BUY
    # Buy 10,000 shares @ 9,000 = 90,000,000 + 100,000 fee
    res_buy = process_transaction({
        "account_id": acc1_id,
        "transaction_type": "BUY",
        "asset_id": asset_id,
        "quantity": 10_000.0,
        "price": 9_000.0,
        "fee": 100_000.0
    }, db_path=db_path)
    assert res_buy["status"] == "SUCCESS"
    # Cash remaining: 99,995,000 - 90,100,000 = 9,895,000
    assert res_buy["new_cash_balance"] == 9_895_000.0

    # Validation: Insufficient cash for oversized BUY
    with pytest.raises(ValueError, match="Insufficient cash balance"):
        process_transaction({
            "account_id": acc1_id,
            "transaction_type": "BUY",
            "asset_id": asset_id,
            "quantity": 5_000.0,
            "price": 9_000.0
        }, db_path=db_path)

    # 3. SELL
    # Sell 4,000 shares @ 9,500 = 38,000,000 - 50,000 fee
    res_sell = process_transaction({
        "account_id": acc1_id,
        "transaction_type": "SELL",
        "asset_id": asset_id,
        "quantity": 4_000.0,
        "price": 9_500.0,
        "fee": 50_000.0
    }, db_path=db_path)
    assert res_sell["status"] == "SUCCESS"
    # Net proceeds: 37,950,000. New cash: 9,895,000 + 37,950,000 = 47,845,000
    assert res_sell["new_cash_balance"] == 47_845_000.0

    # Validation: Cannot sell more than currently held (held: 6,000)
    with pytest.raises(ValueError, match="Insufficient quantity held"):
        process_transaction({
            "account_id": acc1_id,
            "transaction_type": "SELL",
            "asset_id": asset_id,
            "quantity": 10_000.0,
            "price": 9_500.0
        }, db_path=db_path)

    # 4. DIVIDEND
    res_div = process_transaction({
        "account_id": acc1_id,
        "transaction_type": "DIVIDEND",
        "asset_id": asset_id,
        "amount": 1_200_000.0,
        "tax": 120_000.0
    }, db_path=db_path)
    assert res_div["status"] == "SUCCESS"
    # Net dividend: 1,080,000. Cash: 47,845,000 + 1,080,000 = 48,925,000
    assert res_div["new_cash_balance"] == 48_925_000.0

    # 5. INTEREST
    res_int = process_transaction({
        "account_id": acc1_id,
        "transaction_type": "INTEREST",
        "amount": 250_000.0,
        "tax": 50_000.0
    }, db_path=db_path)
    assert res_int["status"] == "SUCCESS"
    # Net interest: 200,000. Cash: 48,925,000 + 200,000 = 49,125,000
    assert res_int["new_cash_balance"] == 49_125_000.0

    # 6. COUPON
    res_coup = process_transaction({
        "account_id": acc1_id,
        "transaction_type": "COUPON",
        "amount": 500_000.0,
        "tax": 50_000.0
    }, db_path=db_path)
    assert res_coup["status"] == "SUCCESS"
    # Net coupon: 450,000. Cash: 49,125,000 + 450,000 = 49,575,000
    assert res_coup["new_cash_balance"] == 49_575_000.0

    # 7. FEE
    res_fee = process_transaction({
        "account_id": acc1_id,
        "transaction_type": "FEE",
        "amount": 25_000.0
    }, db_path=db_path)
    assert res_fee["status"] == "SUCCESS"
    # Cash: 49,575,000 - 25,000 = 49,550,000
    assert res_fee["new_cash_balance"] == 49_550_000.0

    # 8. TAX
    res_tax = process_transaction({
        "account_id": acc1_id,
        "transaction_type": "TAX",
        "amount": 50_000.0
    }, db_path=db_path)
    assert res_tax["status"] == "SUCCESS"
    # Cash: 49,550,000 - 50,000 = 49,500,000
    assert res_tax["new_cash_balance"] == 49_500_000.0

    # 9. WITHDRAWAL
    res_with = process_transaction({
        "account_id": acc1_id,
        "transaction_type": "WITHDRAWAL",
        "amount": 20_000_000.0,
        "fee": 10_000.0
    }, db_path=db_path)
    assert res_with["status"] == "SUCCESS"
    # Cash: 49,500,000 - 20,010,000 = 29,490,000
    assert res_with["new_cash_balance"] == 29_490_000.0

    # Validation: Cannot withdraw more than available cash
    with pytest.raises(ValueError, match="Insufficient cash balance"):
        process_transaction({
            "account_id": acc1_id,
            "transaction_type": "WITHDRAWAL",
            "amount": 50_000_000.0
        }, db_path=db_path)

    # 10. TRANSFER (Inter-Account Same User)
    res_trans = process_transaction({
        "account_id": acc1_id,
        "target_account_id": acc2_id,
        "transaction_type": "TRANSFER",
        "amount": 10_000_000.0,
        "fee": 5_000.0
    }, db_path=db_path)
    assert res_trans["status"] == "SUCCESS"
    assert res_trans["source_cash_balance"] == 19_485_000.0  # 29,490,000 - 10,005,000
    assert res_trans["target_cash_balance"] == 10_000_000.0

    # Validation: Cannot transfer to account owned by different user
    with pytest.raises(ValueError, match="same user"):
        process_transaction({
            "account_id": acc1_id,
            "target_account_id": acc_other["id"],
            "transaction_type": "TRANSFER",
            "amount": 1_000_000.0
        }, db_path=db_path)

    # 11. SPLIT / CORPORATE_ACTION
    res_split = process_transaction({
        "account_id": acc1_id,
        "transaction_type": "SPLIT",
        "asset_id": asset_id,
        "ratio": 2.0
    }, db_path=db_path)
    assert res_split["status"] == "SUCCESS"


def test_w10_5_2_corporate_actions_stock_split(test_db):
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]
    asset_id = test_db["asset_bbca"]

    acc = create_account(user_id, "EQUITY_BROKER", "Indo Premier", db_path=db_path)
    acc_id = acc["id"]
    update_cash_balance(acc_id, 10_000_000.0, db_path=db_path)

    # Initial Position: 100 shares @ Rp 10,000 = Cost Basis Rp 1,000,000
    process_transaction({
        "account_id": acc_id,
        "transaction_type": "BUY",
        "asset_id": asset_id,
        "quantity": 100.0,
        "price": 10_000.0
    }, db_path=db_path)

    holdings_before = get_account_holdings(acc_id, db_path=db_path)
    assert holdings_before[0]["quantity"] == 100.0
    assert holdings_before[0]["total_cost_basis"] == 1_000_000.0
    assert holdings_before[0]["average_cost"] == 10_000.0

    # Execute Stock Split 1:2
    split_res = process_stock_split(acc_id, asset_id, split_from=1, split_to=2, db_path=db_path)
    assert split_res["status"] == "SUCCESS"
    assert split_res["ratio"] == 2.0

    # Verify: 200 shares with total cost basis remains exactly Rp 1,000,000 (avg unit cost Rp 5,000)
    holdings_after = get_account_holdings(acc_id, db_path=db_path)
    assert holdings_after[0]["quantity"] == 200.0
    assert holdings_after[0]["total_cost_basis"] == 1_000_000.0
    assert holdings_after[0]["average_cost"] == 5_000.0

    # Bonus Share (1 bonus for every 4 held = 0.25 bonus ratio) -> 200 * 1.25 = 250 shares
    process_bonus_shares(acc_id, asset_id, bonus_ratio=0.25, db_path=db_path)
    holdings_bonus = get_account_holdings(acc_id, db_path=db_path)
    assert holdings_bonus[0]["quantity"] == 250.0
    assert holdings_bonus[0]["total_cost_basis"] == 1_000_000.0
    assert holdings_bonus[0]["average_cost"] == 4_000.0

    # Cash Dividend on 250 shares @ Rp 100/share = 25,000 gross, 10% tax = 2,500, net = 22,500
    div_res = process_cash_dividend(acc_id, asset_id, dividend_per_share=100.0, tax_pct=10.0, db_path=db_path)
    assert div_res["gross_dividend"] == 25_000.0
    assert div_res["tax"] == 2_500.0
    assert div_res["net_payout"] == 22_500.0


def test_w10_5_3_cost_basis_fifo_and_average_with_corporate_action():
    # 3-tier stepwise purchase:
    # 1. Buy 100 @ 1,000 = 100,000
    # 2. Buy 100 @ 2,000 = 200,000
    # 3. Buy 100 @ 3,000 = 300,000
    # Total: 300 shares, Cost Basis = 600,000 (Average = 2,000)
    txs = [
        {"transaction_type": "BUY", "quantity": 100.0, "price": 1000.0, "fee": 0.0},
        {"transaction_type": "BUY", "quantity": 100.0, "price": 2000.0, "fee": 0.0},
        {"transaction_type": "BUY", "quantity": 100.0, "price": 3000.0, "fee": 0.0},
        {"transaction_type": "SPLIT", "quantity": 2.0, "ratio": 2.0},  # 1:2 Stock Split
        {"transaction_type": "SELL", "quantity": 300.0, "price": 2000.0, "fee": 0.0}  # Sell 300 shares
    ]

    # FIFO Calculation:
    # Lots after split: (200 @ 500), (200 @ 1000), (200 @ 1500)
    # Sell 300 shares:
    # - Consumes 200 @ 500 (Cost: 100,000; Proceeds: 200*2000=400,000; P&L: +300,000)
    # - Consumes 100 @ 1000 (Cost: 100,000; Proceeds: 100*2000=200,000; P&L: +100,000)
    # Total Realized P&L = 400,000
    # Remaining Lots: 100 @ 1000 (100,000) + 200 @ 1500 (300,000) -> Remaining Qty: 300, Remaining Cost: 400,000
    fifo_qty, fifo_cost, fifo_realized = calculate_cost_basis_fifo(txs)
    assert fifo_qty == 300.0
    assert fifo_cost == 400_000.0
    assert fifo_realized == 400_000.0

    # Average Cost Calculation:
    # Total before split: 300 @ 2,000 (600,000)
    # After split: 600 @ 1,000 (600,000)
    # Sell 300 @ 2000:
    # Cost of sold = 300 * 1000 = 300,000. Proceeds = 300 * 2000 = 600,000. Realized P&L = 300,000
    # Remaining: 300 @ 1000 = 300,000
    avg_qty, avg_cost, avg_realized = calculate_cost_basis_average(txs)
    assert avg_qty == 300.0
    assert avg_cost == 300_000.0
    assert avg_realized == 300_000.0


def test_w10_5_4_total_return_calculation(test_db):
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]
    asset_id = test_db["asset_bbca"]

    acc = create_account(user_id, "EQUITY_BROKER", "Trimegah", db_path=db_path)
    acc_id = acc["id"]

    # Deposit 50,000,000
    process_transaction({
        "account_id": acc_id,
        "transaction_type": "DEPOSIT",
        "amount": 50_000_000.0
    }, db_path=db_path)

    # Buy 1,000 shares @ 10,000 = 10,000,000 (fee 50,000)
    process_transaction({
        "account_id": acc_id,
        "transaction_type": "BUY",
        "asset_id": asset_id,
        "quantity": 1_000.0,
        "price": 10_000.0,
        "fee": 50_000.0
    }, db_path=db_path)

    # Sell 500 shares @ 12,000 = 6,000,000 (fee 30,000) -> Realized P&L = ~970,000
    process_transaction({
        "account_id": acc_id,
        "transaction_type": "SELL",
        "asset_id": asset_id,
        "quantity": 500.0,
        "price": 12_000.0,
        "fee": 30_000.0
    }, db_path=db_path)

    # Dividend 300,000 (tax 30,000)
    process_transaction({
        "account_id": acc_id,
        "transaction_type": "DIVIDEND",
        "asset_id": asset_id,
        "amount": 300_000.0,
        "tax": 30_000.0
    }, db_path=db_path)

    # Calculate Total Return
    ret = calculate_account_total_return(acc_id, db_path=db_path)
    # Total Return = Capital Gain + Dividend + Interest + Coupon - Fees - Tax
    assert ret["invested_capital"] == 50_000_000.0
    assert ret["dividend"] == 300_000.0
    assert ret["fees"] == 80_000.0  # 50k + 30k
    assert ret["tax"] == 30_000.0
    assert ret["total_return"] > 0
    assert ret["total_return_pct"] > 0

    # User aggregate return
    user_ret = calculate_user_total_return(user_id, db_path=db_path)
    assert user_ret["user_id"] == user_id
    assert user_ret["total_return"] == ret["total_return"]


def test_w10_5_5_performance_dashboard_multi_period(test_db):
    db_path = test_db["db_path"]
    user_id = test_db["user_id"]
    asset_id = test_db["asset_bbca"]

    acc = create_account(user_id, "EQUITY_BROKER", "Sinarmas", db_path=db_path)
    acc_id = acc["id"]

    process_transaction({"account_id": acc_id, "transaction_type": "DEPOSIT", "amount": 10_000_000.0}, db_path=db_path)
    process_transaction({"account_id": acc_id, "transaction_type": "BUY", "asset_id": asset_id, "quantity": 100.0, "price": 5000.0}, db_path=db_path)

    periods = ["DAILY", "WEEKLY", "MONTHLY", "YTD", "1_YEAR", "SINCE_INCEPTION"]
    for p in periods:
        dash = get_performance_dashboard(user_id, account_id=acc_id, period=p, db_path=db_path)
        assert dash["period"] == p
        assert "portfolio_value" in dash
        assert "invested_capital" in dash
        assert "cash" in dash
        assert "unrealized_pnl" in dash
        assert "realized_pnl" in dash
        assert "dividend" in dash
        assert "fees" in dash
        assert "tax" in dash
        assert "total_return" in dash
        assert dash["portfolio_value"] == 10_000_000.0


def test_w10_5_6_benchmark_comparison():
    # Test outperforming case
    res_out = compare_portfolio_vs_benchmark(portfolio_return_pct=15.5, benchmark_override_return_pct=5.0)
    assert res_out["benchmark_symbol"] == "^JKSE"
    assert res_out["alpha"] == 10.5
    assert res_out["outperforming"] is True
    assert "outperforming" in res_out["summary"]

    # Test underperforming case
    res_under = compare_portfolio_vs_benchmark(portfolio_return_pct=2.0, benchmark_override_return_pct=8.0)
    assert res_under["alpha"] == -6.0
    assert res_under["outperforming"] is False
    assert "underperforming" in res_under["summary"]

    # Test weighted holdings return vs benchmark
    holdings = [
        {"symbol": "BBCA.JK", "current_value": 60_000_000.0, "unrealized_pnl_pct": 20.0},
        {"symbol": "BBRI.JK", "current_value": 40_000_000.0, "unrealized_pnl_pct": 10.0}
    ]
    # Weighted return: 20*0.6 + 10*0.4 = 12 + 4 = 16%
    res_holdings = compare_holdings_vs_benchmark(holdings, benchmark_override_return_pct=10.0)
    assert res_holdings["portfolio_return_pct"] == 16.0
    assert res_holdings["alpha"] == 6.0
    assert res_holdings["outperforming"] is True
