"""
Unit Test Suite for W-V20 Future Value Projection (Fase 3b Net Worth Intelligence)
File: tests/test_wv20_future_value_projection.py
"""

import os
import pytest
from database.db import init_portfolio_db, get_db_connection
from database.models import AssetClass
from modules.portfolio_core.account import create_account
from modules.portfolio_core.asset import get_or_create_asset
from modules.transactions.models import record_transaction
from modules.portfolio_core.holdings_engine import update_account_holdings
from modules.portfolio_core.liability_engine import add_liability
from modules.portfolio_core.future_value_engine import (
    DEFAULT_GROWTH_RATES,
    PHYSICAL_ASSET_CLASSES,
    PROJECTION_DISCLAIMER,
    get_default_growth_rate,
    calculate_projected_value,
    set_custom_growth_rate,
    get_holding_projection,
    get_portfolio_net_worth_projection,
)


@pytest.fixture
def test_db(tmp_path):
    db_file = str(tmp_path / "test_wv20.db")
    init_portfolio_db(db_path=db_file)
    conn = get_db_connection(db_file)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT
        );
        """
    )
    conn.commit()
    conn.close()
    return db_file


def _seed_user(user_id: int, db_path: str):
    conn = get_db_connection(db_path)
    conn.execute(
        "INSERT OR IGNORE INTO users (id, username, email, password_hash) VALUES (?, ?, ?, ?)",
        (user_id, f"user_{user_id}", f"user_{user_id}@test.com", "hash")
    )
    conn.commit()
    conn.close()


def test_default_growth_rates():
    """Verify default annual rates per asset class."""
    assert get_default_growth_rate("PROPERTY") == 0.05
    assert get_default_growth_rate("property") == 0.05
    assert get_default_growth_rate("VEHICLE") == -0.12
    assert get_default_growth_rate("COMMODITY") == 0.06
    assert get_default_growth_rate("EQUITY") == 0.0
    assert get_default_growth_rate("CRYPTO") == 0.0
    assert get_default_growth_rate("FOREX") == 0.0
    assert get_default_growth_rate("DEPOSIT") == 0.0


def test_calculate_projected_value():
    """Verify compound growth projection formula calculation."""
    # 1,000,000,000 @ 5% for 1 year -> 1,050,000,000
    assert calculate_projected_value(1_000_000_000, 0.05, 1) == 1_050_000_000.0
    # 1,000,000,000 @ 5% for 10 years -> 1,628,894,626.78
    val_10y = calculate_projected_value(1_000_000_000, 0.05, 10)
    assert round(val_10y, 2) == 1_628_894_626.78

    # Vehicle depreciation: 300,000,000 @ -12% for 5 years -> 300m * (0.88)^5 = 158,319,575.04
    val_veh_5y = calculate_projected_value(300_000_000, -0.12, 5)
    assert round(val_veh_5y, 2) == 158_319_575.04

    # Edge cases
    assert calculate_projected_value(0, 0.05, 10) == 0.0
    assert calculate_projected_value(1000, 0.05, 0) == 1000.0


def test_holding_projection_and_custom_rate(test_db):
    """Test getting projection for physical asset holding and setting/clearing custom override rate."""
    _seed_user(1, test_db)
    acc = create_account(user_id=1, account_type="PHYSICAL_ASSET", institution_name="Aset Properti", db_path=test_db)
    asset = get_or_create_asset(symbol="RUMAH_BEKASI", asset_class="PROPERTY", name="Rumah Kavling", db_path=test_db)

    record_transaction(
        account_id=acc["id"],
        asset_id=asset["id"],
        transaction_type="BUY",
        quantity=1.0,
        price=1_000_000_000.0,
        amount=1_000_000_000.0,
        db_path=test_db
    )

    holdings = update_account_holdings(acc["id"], db_path=test_db)
    holding_id = holdings[0]["holding_id"]

    # Initial projection (Default rate PROPERTY = 5%)
    proj = get_holding_projection(holding_id, years_list=[1, 5, 10, 20], db_path=test_db)
    assert proj["status"] == "SUCCESS"
    assert proj["asset_class"] == "PROPERTY"
    assert proj["default_growth_rate"] == 0.05
    assert proj["active_growth_rate"] == 0.05
    assert proj["is_custom"] is False
    assert proj["is_projected"] is True
    assert proj["projections"][1] == 1_050_000_000.0
    assert proj["projections"][10] == 1_628_894_626.78
    assert proj["disclaimer"] == PROJECTION_DISCLAIMER

    # Override custom growth rate to 8% (0.08)
    ok = set_custom_growth_rate(holding_id, 0.08, db_path=test_db)
    assert ok is True

    proj_custom = get_holding_projection(holding_id, years_list=[1, 5, 10, 20], db_path=test_db)
    assert proj_custom["is_custom"] is True
    assert proj_custom["custom_growth_rate"] == 0.08
    assert proj_custom["active_growth_rate"] == 0.08
    # 1,000,000,000 * 1.08^1 = 1,080,000,000
    assert proj_custom["projections"][1] == 1_080_000_000.0

    # Reset custom growth rate back to None
    ok_reset = set_custom_growth_rate(holding_id, None, db_path=test_db)
    assert ok_reset is True

    proj_reset = get_holding_projection(holding_id, years_list=[1, 5, 10, 20], db_path=test_db)
    assert proj_reset["is_custom"] is False
    assert proj_reset["custom_growth_rate"] is None
    assert proj_reset["active_growth_rate"] == 0.05
    assert proj_reset["projections"][1] == 1_050_000_000.0


def test_non_physical_holding_not_projected(test_db):
    """Test that non-physical assets (EQUITY/CRYPTO/FOREX/DEPOSIT) are NOT projected (rate 0, value unchanged)."""
    _seed_user(1, test_db)
    acc = create_account(user_id=1, account_type="EQUITY_BROKER", institution_name="BCA Sekuritas", db_path=test_db)
    asset = get_or_create_asset(symbol="BBCA.JK", asset_class="EQUITY", name="Bank Central Asia", db_path=test_db)

    record_transaction(
        account_id=acc["id"],
        asset_id=asset["id"],
        transaction_type="BUY",
        quantity=1000.0,
        price=10000.0,
        amount=10_000_000.0,
        db_path=test_db
    )

    holdings = update_account_holdings(acc["id"], db_path=test_db)
    holding_id = holdings[0]["holding_id"]

    proj = get_holding_projection(holding_id, years_list=[1, 5, 10, 20], db_path=test_db)
    assert proj["status"] == "SUCCESS"
    assert proj["asset_class"] == "EQUITY"
    assert proj["active_growth_rate"] == 0.0
    assert proj["is_projected"] is False
    assert proj["projections"][1] == 10_000_000.0
    assert proj["projections"][10] == 10_000_000.0
    assert proj["projections"][20] == 10_000_000.0


def test_portfolio_net_worth_projection(test_db):
    """
    Test aggregate portfolio projected Net Worth:
    - Physical property: 1,000,000,000 @ +5%/yr for 10y -> 1,628,894,626.78
    - Vehicle: 200,000,000 @ -12%/yr for 10y -> 55,696,499.78
    - Stock (EQUITY): 100,000,000 (no growth) -> 100,000,000.0
    - Cash balance: 50,000,000 (no growth) -> 50,000,000.0
    - Liabilities: 300,000,000 (constant) -> 300,000,000.0
    """
    user_id = 10
    _seed_user(user_id, test_db)

    # Account 1: Physical assets (Deposit 1.2B cash to fund 1.0B property + 200M vehicle purchases)
    acc_phys = create_account(user_id=user_id, account_type="PHYSICAL_ASSET", institution_name="Fisik", db_path=test_db)
    record_transaction(account_id=acc_phys["id"], transaction_type="DEPOSIT", asset_id=None, quantity=1.0, price=1_200_000_000.0, amount=1_200_000_000.0, db_path=test_db)
    asset_prop = get_or_create_asset(symbol="RUMAH_BSD", asset_class="PROPERTY", name="Rumah BSD", db_path=test_db)
    record_transaction(account_id=acc_phys["id"], transaction_type="BUY", asset_id=asset_prop["id"], quantity=1.0, price=1_000_000_000.0, amount=1_000_000_000.0, db_path=test_db)

    asset_veh = get_or_create_asset(symbol="MOBIL_AVANZA", asset_class="VEHICLE", name="Mobil Avanza", db_path=test_db)
    record_transaction(account_id=acc_phys["id"], transaction_type="BUY", asset_id=asset_veh["id"], quantity=1.0, price=200_000_000.0, amount=200_000_000.0, db_path=test_db)

    update_account_holdings(acc_phys["id"], db_path=test_db)

    # Account 2: Equity & Cash
    acc_eq = create_account(user_id=user_id, account_type="EQUITY_BROKER", institution_name="Broker", db_path=test_db)
    asset_eq = get_or_create_asset(symbol="TLKM.JK", asset_class="EQUITY", name="Telkom", db_path=test_db)
    record_transaction(account_id=acc_eq["id"], transaction_type="BUY", asset_id=asset_eq["id"], quantity=10000.0, price=10000.0, amount=100_000_000.0, db_path=test_db)
    from modules.portfolio_core.account import update_cash_balance
    update_cash_balance(acc_eq["id"], 50_000_000.0, db_path=test_db)

    update_account_holdings(acc_eq["id"], db_path=test_db)

    # Add liability to property holding
    h_prop = update_account_holdings(acc_phys["id"], db_path=test_db)[0]
    add_liability(h_prop["holding_id"], "MORTGAGE", outstanding_balance=300_000_000.0, monthly_payment=4000000, db_path=test_db)

    # Get 10Y aggregate net worth projection
    nw_proj = get_portfolio_net_worth_projection(user_id, years=10, db_path=test_db)

    assert nw_proj["status"] == "SUCCESS"
    assert nw_proj["years"] == 10
    # Current assets = 1.0B + 200M + 100M + 50M cash = 1.35B
    assert nw_proj["current_total_assets"] == 1_350_000_000.0
    assert nw_proj["total_liabilities"] == 300_000_000.0
    # Current net worth = 1.35B - 300M = 1.05B
    assert nw_proj["current_net_worth"] == 1_050_000_000.0

    # Projected assets = prop (5%, 10y) + veh (-12%, 10y) + stock (no growth) + cash (no growth)
    val_prop_10y = calculate_projected_value(1_000_000_000, 0.05, 10)
    val_veh_10y = calculate_projected_value(200_000_000, -0.12, 10)
    expected_proj_assets = val_prop_10y + val_veh_10y + 100_000_000.0 + 50_000_000.0
    assert abs(nw_proj["projected_total_assets"] - expected_proj_assets) < 1.0

    # Projected net worth = Projected assets - 300M liabilities (constant)
    expected_proj_nw = expected_proj_assets - 300_000_000.0
    assert abs(nw_proj["projected_net_worth"] - expected_proj_nw) < 1.0
    assert nw_proj["disclaimer"] == PROJECTION_DISCLAIMER


def test_web_api_endpoints_and_idor(monkeypatch, tmp_path):
    """Test Flask Web API endpoints and IDOR protection (403 for unauthorized users)."""
    db_file = str(tmp_path / "test_api_wv20.db")
    init_portfolio_db(db_path=db_file)
    conn = get_db_connection(db_file)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT
        );
        """
    )
    conn.commit()
    conn.close()

    import database.db
    monkeypatch.setattr(database.db, "DB_PATH", db_file)

    # Setup User 1 & Holding
    _seed_user(101, db_file)
    acc1 = create_account(user_id=101, account_type="PHYSICAL_ASSET", institution_name="Akun User 1", db_path=db_file)
    ast1 = get_or_create_asset(symbol="EMAS_ANTAM", asset_class="COMMODITY", name="Emas Logam Mulia", db_path=db_file)
    record_transaction(account_id=acc1["id"], transaction_type="BUY", asset_id=ast1["id"], quantity=100.0, price=1000000.0, amount=100_000_000.0, db_path=db_file)
    holdings1 = update_account_holdings(acc1["id"], db_path=db_file)
    holding_id_user1 = holdings1[0]["holding_id"]

    # Setup User 2 & Account
    _seed_user(102, db_file)
    acc2 = create_account(user_id=102, account_type="PHYSICAL_ASSET", institution_name="Akun User 2", db_path=db_file)

    from web_app import app
    app.config["TESTING"] = True
    client = app.test_client()

    # 1. Access holding projection as User 1 (Authorized 200)
    with client.session_transaction() as sess:
        sess["user_id"] = 101
        sess["user"] = {"id": 101, "email": "user1@test.com"}

    resp1 = client.get(f"/api/portfolio/v10/holdings/{holding_id_user1}/projection")
    assert resp1.status_code == 200
    data1 = resp1.get_json()
    assert data1["status"] == "SUCCESS"
    assert data1["holding_id"] == holding_id_user1
    assert data1["active_growth_rate"] == 0.06

    # 2. Access holding projection as User 2 (IDOR -> 403 Forbidden)
    with client.session_transaction() as sess:
        sess["user_id"] = 102
        sess["user"] = {"id": 102, "email": "user2@test.com"}

    resp_idor = client.get(f"/api/portfolio/v10/holdings/{holding_id_user1}/projection")
    assert resp_idor.status_code == 403

    # 3. Set custom growth rate as User 2 (IDOR -> 403 Forbidden)
    resp_rate_idor = client.post(
        f"/api/portfolio/v10/holdings/{holding_id_user1}/growth-rate",
        json={"growth_rate": 10.0}
    )
    assert resp_rate_idor.status_code == 403

    # 4. Set custom growth rate as User 1 (Authorized 200)
    with client.session_transaction() as sess:
        sess["user_id"] = 101
        sess["user"] = {"id": 101, "email": "user1@test.com"}

    resp_rate_ok = client.post(
        f"/api/portfolio/v10/holdings/{holding_id_user1}/growth-rate",
        json={"growth_rate": 10.0} # 10%
    )
    assert resp_rate_ok.status_code == 200
    data_rate = resp_rate_ok.get_json()
    assert data_rate["success"] is True
    assert data_rate["projection"]["active_growth_rate"] == 0.10

    # 5. Get aggregate net worth projection endpoint
    resp_nw = client.get("/api/portfolio/v10/projections/net-worth?years=10")
    assert resp_nw.status_code == 200
    data_nw = resp_nw.get_json()
    assert data_nw["status"] == "SUCCESS"
    assert data_nw["user_id"] == 101
    assert data_nw["years"] == 10
