"""
Unit and integration tests for Task W-V27:
Legacy Portfolio API unauthenticated write endpoints removal & Portfolio Core integrity.
"""

import os
import pytest
from web_app import app
import modules.auth as auth
import database.db as db_mod
from database.db import init_portfolio_db
from modules.portfolio_core.account import create_account


@pytest.fixture
def client(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_wv27_users.db")
    monkeypatch.setattr(db_mod, "DB_PATH", db_file)
    monkeypatch.setattr(auth, "DB_PATH", db_file)
    monkeypatch.setattr(auth, "DB_DIR", str(tmp_path))
    
    init_portfolio_db(db_path=db_file)
    auth.init_db()

    app.config["TESTING"] = True
    app.config["SECRET_KEY"] = "test-secret-key-wv27"
    with app.test_client() as c:
        yield c, db_file


def _login_user(client, email="wv27_user@example.com", password="Password123!", full_name="WV27 User"):
    with client.session_transaction() as sess:
        sess.clear()
    auth.register_user(email, password, full_name)
    user, err = auth.authenticate_user(email, password)
    assert err is None
    with client.session_transaction() as sess:
        sess["user_id"] = user["id"]
        sess["user_email"] = user["email"]
        sess["user"] = user
    return user


def test_legacy_endpoints_return_404_unauthenticated(client):
    c, _ = client
    legacy_endpoints = [
        ("GET", "/api/portfolio/stats"),
        ("GET", "/api/portfolio/chart"),
        ("GET", "/api/portfolio/chart?period=1M"),
        ("GET", "/api/portfolio/ai-summary"),
        ("POST", "/api/portfolio/update-cash", {"field": "rdn_balance", "value": 1000}),
        ("POST", "/api/portfolio/add-asset", {"category": "Equity", "name": "BBCA", "qty": 100, "price": 9000}),
        ("POST", "/api/portfolio/remove-asset", {"category": "Equity", "name": "BBCA"}),
        ("POST", "/api/portfolio/add-equity", {"ticker": "BBCA", "shares": 100, "avg_price": 9000}),
        ("POST", "/api/portfolio/remove-equity", {"ticker": "BBCA"}),
    ]

    for item in legacy_endpoints:
        method = item[0]
        url = item[1]
        payload = item[2] if len(item) > 2 else None

        if method == "GET":
            resp = c.get(url)
        else:
            resp = c.post(url, json=payload)
        
        assert resp.status_code == 404, f"Expected 404 for {method} {url}, got {resp.status_code}"


def test_legacy_endpoints_return_404_authenticated(client):
    c, _ = client
    # Log in as test user
    _login_user(c)

    legacy_endpoints = [
        ("GET", "/api/portfolio/stats"),
        ("GET", "/api/portfolio/chart"),
        ("GET", "/api/portfolio/chart?period=1M"),
        ("GET", "/api/portfolio/ai-summary"),
        ("POST", "/api/portfolio/update-cash", {"field": "rdn_balance", "value": 1000}),
        ("POST", "/api/portfolio/add-asset", {"category": "Equity", "name": "BBCA", "qty": 100, "price": 9000}),
        ("POST", "/api/portfolio/remove-asset", {"category": "Equity", "name": "BBCA"}),
        ("POST", "/api/portfolio/add-equity", {"ticker": "BBCA", "shares": 100, "avg_price": 9000}),
        ("POST", "/api/portfolio/remove-equity", {"ticker": "BBCA"}),
    ]

    for item in legacy_endpoints:
        method = item[0]
        url = item[1]
        payload = item[2] if len(item) > 2 else None

        if method == "GET":
            resp = c.get(url)
        else:
            resp = c.post(url, json=payload)
        
        assert resp.status_code == 404, f"Expected 404 for authenticated {method} {url}, got {resp.status_code}"


def test_legacy_portfolio_manager_module_and_file_deleted():
    # Attempting to import modules.portfolio_manager must fail
    with pytest.raises(ModuleNotFoundError):
        import modules.portfolio_manager  # type: ignore # noqa: F401

    # data/portfolio.json must not exist
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    portfolio_file = os.path.join(project_root, "data", "portfolio.json")
    assert not os.path.exists(portfolio_file), f"Expected {portfolio_file} to be deleted."


def test_portfolio_core_v10_active_endpoints_healthy(client):
    c, test_db = client

    # 1. Unauthenticated requests to active v10 endpoints must be protected (401 or 302 redirect)
    assert c.get("/portfolio").status_code in [302, 401]
    assert c.get("/api/portfolio/v10/overview").status_code == 401
    assert c.get("/api/portfolio/v10/accounts").status_code == 401
    assert c.get("/api/portfolio/v10/holdings").status_code == 401

    # 2. Authenticated requests to active v10 endpoints must work normally
    user = _login_user(c)
    create_account(user["id"], "Main Account", "BROKERAGE", "Mandiri Sekuritas", "IDR", db_path=test_db)

    # HTML route
    resp_page = c.get("/portfolio")
    assert resp_page.status_code == 200

    # API endpoints
    resp_overview = c.get("/api/portfolio/v10/overview")
    assert resp_overview.status_code == 200
    data_overview = resp_overview.get_json()
    assert "net_worth" in data_overview
    assert "total_portfolio_value" in data_overview
    assert "total_cash" in data_overview
    assert "all_holdings" in data_overview

    resp_accs = c.get("/api/portfolio/v10/accounts")
    assert resp_accs.status_code == 200
    data_accs = resp_accs.get_json()
    assert isinstance(data_accs.get("accounts"), list)

    resp_holdings = c.get("/api/portfolio/v10/holdings")
    assert resp_holdings.status_code == 200
    data_holdings = resp_holdings.get_json()
    assert isinstance(data_holdings.get("holdings"), list)
