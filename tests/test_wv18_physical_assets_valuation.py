"""
Unit Tests for W-V18 (Aset Tidak Bergerak: Kategori & Valuasi Manual)
File: tests/test_wv18_physical_assets_valuation.py
"""

import os
import sys
import sqlite3
import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import database.db
from web_app import app
from database.db import init_portfolio_db
from database.models import AssetClass
from modules.portfolio_core.account import create_account
from modules.portfolio_core.asset import get_or_create_asset, update_asset_price
from modules.transactions.models import record_transaction
from modules.portfolio_core.holdings_engine import (
    update_account_holdings,
    edit_holding_position,
    mark_holding_valued,
    PHYSICAL_ASSET_CLASSES,
)


@pytest.fixture
def setup_db(tmp_path, monkeypatch):
    """Sets up an isolated SQLite database and monkeypatches database connection."""
    db_file = str(tmp_path / "test_wv18.db")
    app.config['TESTING'] = True

    monkeypatch.setattr(database.db, "DB_PATH", db_file)
    if hasattr(database.db, "get_db_connection"):
        orig_get_db = database.db.get_db_connection
        monkeypatch.setattr(database.db, "get_db_connection", lambda db_path=None: orig_get_db(db_path or db_file))

    init_portfolio_db(db_path=db_file)
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT,
            full_name TEXT,
            provider TEXT DEFAULT 'email',
            role TEXT DEFAULT 'free',
            email_verified INTEGER DEFAULT 0,
            verification_code TEXT,
            reset_token TEXT,
            reset_token_expires TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            last_login_at TEXT,
            failed_attempts INTEGER DEFAULT 0,
            locked_until TEXT
        );
    """)
    cursor.execute("INSERT OR REPLACE INTO users (id, email, full_name) VALUES (30, 'v18@test.com', 'Test V18')")
    conn.commit()
    conn.close()

    client = app.test_client()
    with client.session_transaction() as sess:
        sess['user_id'] = 30
        sess['user_email'] = 'v18@test.com'
        sess['user_name'] = 'Test V18'

    return client, db_file


# --- A. AssetClass enum ---

def test_asset_class_enum_has_property_and_vehicle():
    assert AssetClass.PROPERTY.value == "PROPERTY"
    assert AssetClass.VEHICLE.value == "VEHICLE"
    # COMMODITY reused as-is for precious metals, no new enum needed for it
    assert AssetClass.COMMODITY.value == "COMMODITY"


def test_get_or_create_asset_accepts_property_and_vehicle(setup_db):
    _, db_file = setup_db
    property_asset = get_or_create_asset("RUMAH_KENANGA", asset_class="PROPERTY", name="Rumah Jl. Kenanga", db_path=db_file)
    vehicle_asset = get_or_create_asset("AVANZA_2022", asset_class="VEHICLE", name="Toyota Avanza 2022", db_path=db_file)
    assert property_asset["asset_class"] == "PROPERTY"
    assert vehicle_asset["asset_class"] == "VEHICLE"


# --- Migration: idempotent ALTER TABLE for last_valued_at ---

def test_holdings_table_has_last_valued_at_column(setup_db):
    _, db_file = setup_db
    conn = sqlite3.connect(db_file)
    cols = [row[1] for row in conn.execute("PRAGMA table_info(holdings)").fetchall()]
    conn.close()
    assert "last_valued_at" in cols


def test_migration_is_idempotent_on_pre_existing_db_without_column(tmp_path):
    """Simulates a DB created before W-V18 (holdings table with no last_valued_at column)
    and verifies init_portfolio_db() adds the column safely without touching existing data."""
    db_file = str(tmp_path / "legacy_pre_wv18.db")
    conn = sqlite3.connect(db_file)
    conn.execute("""
        CREATE TABLE holdings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id INTEGER NOT NULL,
            asset_id INTEGER NOT NULL,
            quantity REAL DEFAULT 0,
            average_cost REAL DEFAULT 0,
            current_value REAL DEFAULT 0,
            unrealized_pnl REAL DEFAULT 0,
            realized_pnl REAL DEFAULT 0,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(account_id, asset_id)
        )
    """)
    conn.execute(
        "INSERT INTO holdings (account_id, asset_id, quantity, average_cost, current_value) VALUES (1, 1, 10.0, 5000.0, 50000.0)"
    )
    conn.commit()
    conn.close()

    # Running init twice must not fail and must not touch the pre-existing row.
    init_portfolio_db(db_path=db_file)
    init_portfolio_db(db_path=db_file)

    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    cols = [row[1] for row in conn.execute("PRAGMA table_info(holdings)").fetchall()]
    row = conn.execute("SELECT * FROM holdings WHERE account_id = 1 AND asset_id = 1").fetchone()
    conn.close()

    assert "last_valued_at" in cols
    assert row["quantity"] == 10.0
    assert row["average_cost"] == 5000.0
    assert row["current_value"] == 50000.0
    assert row["last_valued_at"] is None


# --- B. Manual valuation workflow ---

def test_edit_holding_position_stamps_last_valued_at_for_physical_asset(setup_db):
    _, db_file = setup_db
    acc = create_account(user_id=30, account_type="PHYSICAL_ASSET", institution_name="Aset Fisik Pribadi", db_path=db_file)
    asset = get_or_create_asset("RUMAH_KENANGA", asset_class="PROPERTY", name="Rumah Jl. Kenanga", db_path=db_file)

    record_transaction(
        account_id=acc["id"],
        transaction_type="BUY",
        asset_id=asset["id"],
        quantity=1.0,
        price=800000000.0,
        amount=800000000.0,
        transaction_date="2024-01-01",
        db_path=db_file
    )
    update_account_holdings(acc["id"], db_path=db_file)

    res = edit_holding_position(
        acc["id"], asset["id"],
        new_quantity=1.0, new_average_cost=950000000.0,
        db_path=db_file, notes="berdasarkan NJOP terbaru"
    )
    assert res["success"] is True
    holding = res["holding"]
    assert holding["average_cost"] == 950000000.0
    assert holding["last_valued_at"] is not None

    # Verify the note was persisted onto the underlying BUY transaction
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    tx = conn.execute(
        "SELECT notes FROM transactions WHERE account_id = ? AND asset_id = ? AND transaction_type = 'BUY'",
        (acc["id"], asset["id"])
    ).fetchone()
    conn.close()
    assert "NJOP" in (tx["notes"] or "")


def test_edit_holding_position_does_not_stamp_valuation_for_equity(setup_db):
    """Non-physical asset classes (e.g. EQUITY) must NOT get last_valued_at stamped —
    that field is exclusive to the manual valuation workflow for PROPERTY/VEHICLE/COMMODITY."""
    _, db_file = setup_db
    acc = create_account(user_id=30, account_type="EQUITY_BROKER", institution_name="Sekuritas Test", db_path=db_file)
    asset = get_or_create_asset("BBCA.JK", asset_class="EQUITY", name="Bank Central Asia", db_path=db_file)

    record_transaction(
        account_id=acc["id"], transaction_type="BUY", asset_id=asset["id"],
        quantity=1000.0, price=8000.0, amount=8000000.0,
        transaction_date="2025-01-01", db_path=db_file
    )
    update_account_holdings(acc["id"], db_path=db_file)

    res = edit_holding_position(acc["id"], asset["id"], new_quantity=2000.0, new_average_cost=8500.0, db_path=db_file)
    assert res["success"] is True
    assert res["holding"]["last_valued_at"] is None


def test_mark_holding_valued_returns_fresh_timestamp(setup_db):
    _, db_file = setup_db
    acc = create_account(user_id=30, account_type="PHYSICAL_ASSET", institution_name="Aset Fisik Pribadi", db_path=db_file)
    asset = get_or_create_asset("EMAS_ANTAM_50GR", asset_class="COMMODITY", name="Emas Antam 50gr", db_path=db_file)
    record_transaction(
        account_id=acc["id"], transaction_type="BUY", asset_id=asset["id"],
        quantity=50.0, price=1500000.0, amount=75000000.0,
        transaction_date="2025-01-01", db_path=db_file
    )
    update_account_holdings(acc["id"], db_path=db_file)

    timestamp = mark_holding_valued(acc["id"], asset["id"], db_path=db_file)
    assert timestamp is not None


def test_holdings_recalculation_preserves_last_valued_at(setup_db):
    """update_account_holdings() recalculates quantity/value from transactions on every call
    (e.g. triggered by an unrelated BUY in another account) — it must never wipe a holding's
    manually-set last_valued_at timestamp."""
    _, db_file = setup_db
    acc = create_account(user_id=30, account_type="PHYSICAL_ASSET", institution_name="Aset Fisik Pribadi", db_path=db_file)
    asset = get_or_create_asset("AVANZA_2022", asset_class="VEHICLE", name="Toyota Avanza 2022", db_path=db_file)
    record_transaction(
        account_id=acc["id"], transaction_type="BUY", asset_id=asset["id"],
        quantity=1.0, price=180000000.0, amount=180000000.0,
        transaction_date="2025-01-01", db_path=db_file
    )
    update_account_holdings(acc["id"], db_path=db_file)
    stamped_at = mark_holding_valued(acc["id"], asset["id"], db_path=db_file)
    assert stamped_at is not None

    # Recalculate again (simulating a subsequent unrelated transaction elsewhere)
    recalculated = update_account_holdings(acc["id"], db_path=db_file)
    target = next(h for h in recalculated if h["asset_id"] == asset["id"])
    assert target["last_valued_at"] == stamped_at


# --- API endpoint integration ---

def test_add_physical_asset_transaction_auto_creates_physical_account(setup_db):
    client, db_file = setup_db
    payload = {
        "transaction_type": "BUY",
        "symbol": "RUMAH_TEST_API",
        "asset_class": "PROPERTY",
        "quantity": 1,
        "price": 700000000,
        "amount": 700000000,
        "transaction_date": "2025-06-01"
    }
    resp = client.post("/api/portfolio/v10/transactions/add", json=payload)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["success"] is True

    holdings_resp = client.get("/api/portfolio/v10/holdings")
    assert holdings_resp.status_code == 200
    holdings = holdings_resp.get_json()["holdings"]
    match = [h for h in holdings if h["symbol"] == "RUMAH_TEST_API"]
    assert len(match) == 1
    assert match[0]["asset_class"] == "PROPERTY"
    assert match[0]["last_valued_at"] is not None  # stamped at creation (W-V18)

    # The auto-created account backing this holding must be PHYSICAL_ASSET (not EQUITY_BROKER fallback)
    accounts_resp = client.get("/api/portfolio/v10/accounts")
    accounts = accounts_resp.get_json()["accounts"]
    matching_acc = next(a for a in accounts if a["id"] == match[0]["account_id"])
    assert matching_acc["account_type"] == "PHYSICAL_ASSET"


def test_holdings_edit_endpoint_accepts_valuation_notes(setup_db):
    client, db_file = setup_db
    acc = create_account(user_id=30, account_type="PHYSICAL_ASSET", institution_name="Aset Fisik Pribadi", db_path=db_file)
    asset = get_or_create_asset("AVANZA_TEST_API", asset_class="VEHICLE", name="Toyota Avanza", db_path=db_file)
    record_transaction(
        account_id=acc["id"], transaction_type="BUY", asset_id=asset["id"],
        quantity=1.0, price=150000000.0, amount=150000000.0,
        transaction_date="2025-01-01", db_path=db_file
    )
    update_account_holdings(acc["id"], db_path=db_file)

    payload = {
        "account_id": acc["id"],
        "asset_id": asset["id"],
        "quantity": 1.0,
        "average_cost": 140000000.0,
        "notes": "estimasi showroom"
    }
    resp = client.post("/api/portfolio/v10/holdings/edit", json=payload)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["success"] is True
    assert body["holding"]["average_cost"] == 140000000.0
    assert body["holding"]["last_valued_at"] is not None


def test_physical_asset_classes_constant_matches_new_enum_values():
    assert PHYSICAL_ASSET_CLASSES == {"PROPERTY", "VEHICLE", "COMMODITY"}


# --- Track A guard rail ---

def test_track_a_files_untouched_exist_w18():
    """Sanity smoke check that Track A core files are present and were not the target of this task."""
    core_files = [
        "modules/scoring.py",
        "modules/risk.py",
        "modules/recommendation.py",
        "modules/market_regime.py"
    ]
    for f in core_files:
        assert os.path.exists(f), f"Required Track A file {f} missing!"
