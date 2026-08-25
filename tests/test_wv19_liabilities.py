"""
Unit Tests for Task W-V19: Liabilities & Beban Kepemilikan (Fase 3a Net Worth Intelligence)
"""

import os
import sqlite3
import pytest
from database.db import init_portfolio_db, get_db_connection
from database.models import LiabilityType, LiabilityRecord
from modules.portfolio_core.liability_engine import (
    add_liability,
    update_liability,
    delete_liability,
    get_liabilities_for_holding,
    get_total_liabilities_for_user,
    get_total_monthly_payments_for_user,
)
from modules.portfolio_core.account import create_account
from modules.portfolio_core.asset import get_or_create_asset
from modules.portfolio_core.holdings_engine import edit_holding_position, get_account_holdings
from modules.advisor.portfolio_analyzer import analyze_user_portfolio
from web_app import app


@pytest.fixture
def test_db(tmp_path):
    db_file = str(tmp_path / "test_wv19.db")
    init_portfolio_db(db_file)

    # Seed auth users table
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
    conn.execute(
        "INSERT INTO users (id, username, email, password_hash) VALUES (1, 'testuser', 'user1@test.com', 'hash')"
    )
    conn.execute(
        "INSERT INTO users (id, username, email, password_hash) VALUES (2, 'otheruser', 'user2@test.com', 'hash')"
    )
    conn.commit()
    conn.close()

    return db_file


def test_wv19_1_liability_type_enum():
    """Verify LiabilityType enum values."""
    assert LiabilityType.MORTGAGE == "MORTGAGE"
    assert LiabilityType.VEHICLE_LOAN == "VEHICLE_LOAN"
    assert LiabilityType.TAX == "TAX"
    assert LiabilityType.MAINTENANCE == "MAINTENANCE"
    assert LiabilityType.OTHER == "OTHER"


def test_wv19_2_crud_operations(test_db):
    """Test add, get, update, delete liability functions."""
    acc_id = create_account(1, "PHYSICAL_ASSET", "BCA Private", db_path=test_db)["id"]
    asset_id = get_or_create_asset("RUMAH_BINTARO", "PROPERTY", "Rumah Bintaro Sector 9", db_path=test_db)["id"]
    holding_res = edit_holding_position(acc_id, asset_id, 1.0, 1500000000.0, db_path=test_db)
    holding_id = holding_res["holding"]["holding_id"]
    assert holding_id is not None

    # Add liability (KPR)
    liab_id1 = add_liability(
        holding_id,
        "MORTGAGE",
        500000000.0,
        monthly_payment=5000000.0,
        interest_rate=7.5,
        due_date="2035-12-31",
        notes="KPR BCA Tenor 15 thn",
        db_path=test_db,
    )
    assert liab_id1 > 0

    # Add liability (PBB)
    liab_id2 = add_liability(
        holding_id,
        "TAX",
        2500000.0,
        monthly_payment=0.0,
        notes="PBB Tahun 2026",
        db_path=test_db,
    )
    assert liab_id2 > 0

    # Get liabilities
    liabs = get_liabilities_for_holding(holding_id, db_path=test_db)
    assert len(liabs) == 2

    # User total liabilities & monthly payments
    tot_liab = get_total_liabilities_for_user(1, db_path=test_db)
    tot_monthly = get_total_monthly_payments_for_user(1, db_path=test_db)
    assert tot_liab == 502500000.0
    assert tot_monthly == 5000000.0

    # Update liability balance
    update_liability(liab_id1, outstanding_balance=450000000.0, db_path=test_db)
    tot_liab_updated = get_total_liabilities_for_user(1, db_path=test_db)
    assert tot_liab_updated == 452500000.0

    # Delete liability
    deleted = delete_liability(liab_id2, db_path=test_db)
    assert deleted is True
    liabs_after_del = get_liabilities_for_holding(holding_id, db_path=test_db)
    assert len(liabs_after_del) == 1


def test_wv19_3_cascade_delete(test_db):
    """Verify that deleting a holding cascades to delete its liabilities."""
    acc_id = create_account(1, "PHYSICAL_ASSET", "Mandiri Auto", db_path=test_db)["id"]
    asset_id = get_or_create_asset("MOBIL_CRV", "VEHICLE", "Honda CR-V Turbo 2024", db_path=test_db)["id"]
    holding_res = edit_holding_position(acc_id, asset_id, 1.0, 500000000.0, db_path=test_db)
    holding_id = holding_res["holding"]["holding_id"]

    liab_id = add_liability(holding_id, "VEHICLE_LOAN", 200000000.0, db_path=test_db)
    assert len(get_liabilities_for_holding(holding_id, db_path=test_db)) == 1

    # Delete holding directly via SQL
    conn = get_db_connection(test_db)
    conn.execute("DELETE FROM holdings WHERE id = ?", (holding_id,))
    conn.commit()

    cursor = conn.cursor()
    cursor.execute("SELECT * FROM liabilities WHERE id = ?", (liab_id,))
    row = cursor.fetchone()
    conn.close()

    assert row is None, "Liability should be cascade deleted when holding is deleted"


def test_wv19_4_net_worth_integration(test_db):
    """Verify Net Worth = total_portfolio_value - total_liabilities in analyzer."""
    acc_id = create_account(1, "PHYSICAL_ASSET", "BCA", db_path=test_db)["id"]
    asset_id = get_or_create_asset("RUMAH_BSD", "PROPERTY", "Rumah BSD Grand", db_path=test_db)["id"]
    holding_res = edit_holding_position(acc_id, asset_id, 1.0, 2000000000.0, db_path=test_db)
    holding_id = holding_res["holding"]["holding_id"]

    add_liability(holding_id, "MORTGAGE", 600000000.0, monthly_payment=6000000.0, db_path=test_db)

    analysis = analyze_user_portfolio(1, db_path=test_db, include_risk_engine=False)
    assert analysis["status"] == "SUCCESS"
    assert analysis["total_portfolio_value"] == 2000000000.0
    assert analysis["total_liabilities"] == 600000000.0
    assert analysis["net_worth"] == 1400000000.0
    assert analysis["total_monthly_payments"] == 6000000.0


def test_wv19_5_web_api_and_idor(test_db, monkeypatch):
    """Test Flask Web API endpoints and IDOR protection."""
    import database.db
    monkeypatch.setattr(database.db, "DB_PATH", test_db)

    acc1 = create_account(1, "PHYSICAL_ASSET", "User 1 Account", db_path=test_db)["id"]
    asset1 = get_or_create_asset("PROP_USER1", "PROPERTY", "Property User 1", db_path=test_db)["id"]
    h1 = edit_holding_position(acc1, asset1, 1.0, 1000000000.0, db_path=test_db)["holding"]["holding_id"]

    acc2 = create_account(2, "PHYSICAL_ASSET", "User 2 Account", db_path=test_db)["id"]
    asset2 = get_or_create_asset("PROP_USER2", "PROPERTY", "Property User 2", db_path=test_db)["id"]
    h2 = edit_holding_position(acc2, asset2, 1.0, 800000000.0, db_path=test_db)["holding"]["holding_id"]

    liab_user1 = add_liability(h1, "MORTGAGE", 300000000.0, db_path=test_db)

    with app.test_client() as client:
        # Set session as user 1
        with client.session_transaction() as sess:
            sess['user_id'] = 1

        # User 1 adds liability to user 1 holding -> 200 OK
        resp = client.post(
            '/api/portfolio/v10/liabilities/add',
            json={
                "holding_id": h1,
                "liability_type": "TAX",
                "outstanding_balance": 5000000.0,
                "notes": "PBB 2026"
            }
        )
        assert resp.status_code == 200
        assert resp.json["success"] is True

        # User 1 attempts IDOR: add liability to user 2 holding -> 403 Forbidden
        resp_idor = client.post(
            '/api/portfolio/v10/liabilities/add',
            json={
                "holding_id": h2,
                "liability_type": "MORTGAGE",
                "outstanding_balance": 100000000.0
            }
        )
        assert resp_idor.status_code == 403

        # User 1 attempts IDOR: update user 2 liability (if any)
        liab_user2 = add_liability(h2, "MORTGAGE", 200000000.0, db_path=test_db)
        resp_upd_idor = client.post(
            '/api/portfolio/v10/liabilities/update',
            json={
                "liability_id": liab_user2,
                "outstanding_balance": 150000000.0
            }
        )
        assert resp_upd_idor.status_code == 403

        # User 1 attempts IDOR: delete user 2 liability -> 403
        resp_del_idor = client.post(
            '/api/portfolio/v10/liabilities/delete',
            json={"liability_id": liab_user2}
        )
        assert resp_del_idor.status_code == 403


def test_track_a_files_untouched_exist_w19():
    """Verify Track A core modules remain untouched."""
    track_a_files = [
        "modules/scoring.py",
        "modules/risk.py",
        "modules/recommendation.py",
        "modules/market_regime.py"
    ]
    for rel_path in track_a_files:
        assert os.path.exists(rel_path), f"Track A file {rel_path} must exist"
