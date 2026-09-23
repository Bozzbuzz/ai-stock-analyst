"""
Unit and Integration Tests for W-V31: Benchmark Data Foundation
Tests coverage:
1. Database schema, table creation, and unique constraint (symbol, date)
2. Canonical benchmark registry and metadata
3. Daily return calculation logic
4. Default benchmarks seeding and idempotency
5. Benchmark series retrieval and financial metrics (CAGR, Volatility, Max Drawdown)
6. Period filtering (1M, 3M, 6M, 1Y, YTD, ALL)
7. Fetch and store ingestion resilience with network fallback
8. Flask API endpoints (/api/benchmarks/*) authentication and responses
9. Hard constraint verification: Track A modules remain untouched (0 lines diff)
"""

import os
import sys
import sqlite3
import pytest
import subprocess
from unittest.mock import patch, MagicMock
import pandas as pd

from database.db import init_portfolio_db, get_db_connection
from modules.performance.benchmark_engine import (
    BENCHMARK_REGISTRY,
    get_available_benchmarks,
    calculate_daily_returns,
    seed_default_benchmarks,
    fetch_and_store_benchmark_data,
    get_benchmark_series,
    get_benchmark_performance_summary,
    _generate_synthetic_benchmark_history
)
from web_app import app


@pytest.fixture
def temp_db(tmp_path):
    """Provides a fresh isolated SQLite database with initial schema."""
    db_file = str(tmp_path / "test_benchmark.db")
    init_portfolio_db(db_file)
    return db_file


@pytest.fixture
def client(temp_db):
    """Provides a test Flask client configured with the temporary database."""
    app.config['TESTING'] = True
    app.config['WTF_CSRF_ENABLED'] = False
    
    # Patch get_db_connection in benchmark_engine to use temp_db by default
    with patch("modules.performance.benchmark_engine.get_db_connection", side_effect=lambda p=None: get_db_connection(p or temp_db)):
        with app.test_client() as client:
            yield client


# ==============================================================================
# 1. DATABASE SCHEMA & CONSTRAINTS TESTS
# ==============================================================================

def test_benchmark_schema_creation(temp_db):
    """Verify that benchmarks table and index are created properly."""
    conn = get_db_connection(temp_db)
    cursor = conn.cursor()
    
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='benchmarks'")
    assert cursor.fetchone() is not None, "benchmarks table should exist"

    cursor.execute("PRAGMA table_info(benchmarks)")
    columns = {row["name"]: row["type"] for row in cursor.fetchall()}
    
    assert "symbol" in columns
    assert "name" in columns
    assert "asset_class" in columns
    assert "date" in columns
    assert "price" in columns
    assert "return_pct" in columns
    conn.close()


def test_benchmark_unique_constraint(temp_db):
    """Verify unique constraint on (symbol, date)."""
    conn = get_db_connection(temp_db)
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO benchmarks (symbol, name, asset_class, date, price, return_pct)
        VALUES ('^JKSE', 'IHSG', 'EQUITY', '2026-09-01', 7000.0, 0.0)
    """)
    conn.commit()

    # Second insert with identical (symbol, date) should raise IntegrityError
    with pytest.raises(sqlite3.IntegrityError):
        cursor.execute("""
            INSERT INTO benchmarks (symbol, name, asset_class, date, price, return_pct)
            VALUES ('^JKSE', 'IHSG', 'EQUITY', '2026-09-01', 7050.0, 0.71)
        """)
        conn.commit()

    conn.close()


# ==============================================================================
# 2. REGISTRY & METADATA TESTS
# ==============================================================================

def test_available_benchmarks_registry():
    """Verify standard benchmarks registry covers all required assets."""
    benchmarks = get_available_benchmarks()
    assert len(benchmarks) >= 5
    
    symbols = {b["symbol"] for b in benchmarks}
    expected = {"^JKSE", "^GSPC", "GC=F", "USDIDR=X", "BES_IND"}
    assert expected.issubset(symbols), f"Missing expected benchmarks: {expected - symbols}"

    for b in benchmarks:
        assert "symbol" in b
        assert "name" in b
        assert "asset_class" in b
        assert "currency" in b
        assert "description" in b
        assert b["asset_class"] in {"EQUITY", "COMMODITY", "FOREX", "FIXED_INCOME"}


# ==============================================================================
# 3. DAILY RETURN CALCULATION TESTS
# ==============================================================================

def test_calculate_daily_returns_empty():
    assert calculate_daily_returns([]) == []


def test_calculate_daily_returns_single():
    res = calculate_daily_returns([("2026-09-01", 100.0)])
    assert len(res) == 1
    assert res[0]["return_pct"] == 0.0
    assert res[0]["price"] == 100.0


def test_calculate_daily_returns_math():
    raw = [
        ("2026-09-01", 100.0),
        ("2026-09-02", 105.0), # +5.0%
        ("2026-09-03", 102.0), # (102 - 105) / 105 = -2.8571%
        ("2026-09-04", 102.0), # 0.0%
    ]
    res = calculate_daily_returns(raw)
    assert len(res) == 4
    assert res[0]["return_pct"] == 0.0
    assert res[1]["return_pct"] == 5.0
    assert res[2]["return_pct"] == -2.8571
    assert res[3]["return_pct"] == 0.0


# ==============================================================================
# 4. SEEDING & METRICS ENGINE TESTS
# ==============================================================================

def test_seed_default_benchmarks_idempotency(temp_db):
    """Ensure seeding is idempotent and does not create duplicate rows."""
    count1 = seed_default_benchmarks(db_path=temp_db)
    assert count1 > 0

    # Second call without force should return existing count without adding
    count2 = seed_default_benchmarks(db_path=temp_db, force=False)
    assert count2 == count1

    # Force re-seeding should overwrite cleanly
    count3 = seed_default_benchmarks(db_path=temp_db, force=True)
    assert count3 == count1


def test_get_benchmark_series_metrics(temp_db):
    """Ensure financial performance metrics (cumulative return, CAGR, volatility, MDD) compute correctly."""
    seed_default_benchmarks(db_path=temp_db)
    
    series = get_benchmark_series("^JKSE", period="1Y", db_path=temp_db)
    assert series["symbol"] == "^JKSE"
    assert series["name"] == "IHSG (IDX Composite)"
    assert series["asset_class"] == "EQUITY"
    assert series["currency"] == "IDR"
    assert series["start_price"] > 0
    assert series["latest_price"] > 0
    assert "cumulative_return_pct" in series
    assert "annualized_return_pct" in series
    assert "volatility_annualized_pct" in series
    assert "max_drawdown_pct" in series
    assert series["max_drawdown_pct"] <= 0.0
    assert len(series["data"]) > 0


def test_get_benchmark_series_periods(temp_db):
    """Test period filtering (1M, 3M, 6M, YTD, 1Y)."""
    seed_default_benchmarks(db_path=temp_db)

    for p in ["1M", "3M", "6M", "YTD", "1Y", "ALL"]:
        res = get_benchmark_series("^JKSE", period=p, db_path=temp_db)
        assert res["symbol"] == "^JKSE"
        assert res["data_count"] > 0


def test_get_benchmark_performance_summary(temp_db):
    """Test summary cards generation for all benchmark indices."""
    seed_default_benchmarks(db_path=temp_db)
    
    summary = get_benchmark_performance_summary(period="1Y", db_path=temp_db)
    assert len(summary) >= 5
    symbols = {s["symbol"] for s in summary}
    assert "^JKSE" in symbols
    assert "^GSPC" in symbols
    assert "GC=F" in symbols
    assert "USDIDR=X" in symbols
    assert "BES_IND" in symbols


# ==============================================================================
# 5. FETCH & STORE INGESTION RESILIENCE TESTS
# ==============================================================================

def test_fetch_and_store_invalid_symbol(temp_db):
    with pytest.raises(ValueError):
        fetch_and_store_benchmark_data("INVALID_INDEX_99", db_path=temp_db)


def test_fetch_and_store_network_failure_fallback(temp_db):
    """Verify graceful fallback to deterministic synthetic history when network fails."""
    with patch("yfinance.Ticker", side_effect=Exception("Network connection timeout")):
        records = fetch_and_store_benchmark_data("^JKSE", period="1y", db_path=temp_db)
        assert records > 0

        # Verify records stored in DB
        series = get_benchmark_series("^JKSE", db_path=temp_db)
        assert series["data_count"] > 0


def test_fetch_and_store_with_mocked_yfinance(temp_db):
    """Verify ingestion when yfinance returns valid dataframe."""
    dates = pd.date_range("2026-01-01", periods=5, freq="B")
    mock_df = pd.DataFrame({
        "Close": [7000.0, 7050.0, 7100.0, 7080.0, 7120.0]
    }, index=dates)

    mock_ticker = MagicMock()
    mock_ticker.history.return_value = mock_df

    with patch("yfinance.Ticker", return_value=mock_ticker):
        count = fetch_and_store_benchmark_data("^JKSE", period="1mo", db_path=temp_db)
        assert count == 5
        series = get_benchmark_series("^JKSE", start_date="2026-01-01", end_date="2026-01-08", db_path=temp_db)
        assert series["data_count"] == 5
        assert series["start_price"] == 7000.0
        assert series["latest_price"] == 7120.0


# ==============================================================================
# 6. FLASK API ENDPOINT TESTS
# ==============================================================================

def test_benchmarks_api_unauthorized(client):
    """Ensure all /api/benchmarks routes require authentication (401)."""
    assert client.get("/api/benchmarks/list").status_code == 401
    assert client.get("/api/benchmarks/returns").status_code == 401
    assert client.get("/api/benchmarks/summary").status_code == 401
    assert client.post("/api/benchmarks/sync").status_code == 401


def test_benchmarks_api_authorized(client, temp_db):
    """Ensure authenticated requests to /api/benchmarks return 200 with structured JSON."""
    seed_default_benchmarks(db_path=temp_db)

    with client.session_transaction() as sess:
        sess['user_id'] = 1

    # 1. /api/benchmarks/list
    resp = client.get("/api/benchmarks/list")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "SUCCESS"
    assert len(data["benchmarks"]) >= 5

    # 2. /api/benchmarks/returns
    resp = client.get("/api/benchmarks/returns?symbol=^JKSE&period=1Y")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "SUCCESS"
    assert data["benchmark"]["symbol"] == "^JKSE"
    assert "cumulative_return_pct" in data["benchmark"]

    # 3. /api/benchmarks/returns with invalid symbol -> 400
    resp_err = client.get("/api/benchmarks/returns?symbol=UNKNOWN_SYMBOL")
    assert resp_err.status_code == 400
    assert resp_err.get_json()["status"] == "ERROR"

    # 4. /api/benchmarks/summary
    resp = client.get("/api/benchmarks/summary?period=1Y")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "SUCCESS"
    assert len(data["benchmarks"]) >= 5

    # 5. /api/benchmarks/sync
    resp = client.post("/api/benchmarks/sync", json={"symbol": "BES_IND"})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "SUCCESS"


# ==============================================================================
# 7. HARD CONSTRAINT: TRACK A ZERO DIFF VERIFICATION
# ==============================================================================

def test_track_a_modules_untouched():
    """Verify that Track A modules have 0 lines modified as per AGENTS.md."""
    track_a_files = [
        "modules/scoring.py",
        "modules/risk.py",
        "modules/recommendation.py",
        "modules/market_regime.py"
    ]
    for filepath in track_a_files:
        res = subprocess.run(
            ["git", "diff", "--stat", "main", "--", filepath],
            capture_output=True,
            text=True
        )
        assert res.stdout.strip() == "", f"Track A file {filepath} has unexpected changes: {res.stdout}"
