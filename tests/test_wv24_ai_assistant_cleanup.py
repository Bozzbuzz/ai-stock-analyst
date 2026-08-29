import pytest
import json
from unittest.mock import patch, MagicMock
from web_app import app
import modules.auth as auth
import database.db as db_mod
from database.db import init_portfolio_db

@pytest.fixture
def client(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_wv24_users.db")
    monkeypatch.setattr(db_mod, "DB_PATH", db_file)
    monkeypatch.setattr(auth, "DB_PATH", db_file)
    monkeypatch.setattr(auth, "DB_DIR", str(tmp_path))
    
    init_portfolio_db(db_path=db_file)
    auth.init_db()

    app.config['TESTING'] = True
    app.config['SECRET_KEY'] = 'test-secret-key-wv24'
    
    with app.test_client() as c:
        yield c, db_file


def _login_user(client, email="wv24_user@example.com", password="Password123!", full_name="WV24 User"):
    with client.session_transaction() as sess:
        sess.clear()
    auth.register_user(email, password, full_name)
    user, err = auth.authenticate_user(email, password)
    assert err is None
    with client.session_transaction() as sess:
        sess['user_id'] = user['id']
        sess['user_email'] = user['email']
        sess['user'] = user
    return user


def test_legacy_ai_assistant_endpoint_removed_returns_404(client):
    """Test that POST /api/ai-assistant is completely removed (returns 404), closing unauthenticated AI API abuse vector."""
    c, db_file = client
    
    # 1. Anonymous request without session
    resp = c.post('/api/ai-assistant', json={"page_type": "dashboard", "message": "halo test tanpa login"})
    assert resp.status_code == 404
    
    # 2. Authenticated request
    user = _login_user(c)
    resp_auth = c.post('/api/ai-assistant', json={"page_type": "dashboard", "message": "halo test dengan login"})
    assert resp_auth.status_code == 404


def test_active_ai_advisor_page_and_endpoints_protected_and_operational(client):
    """Test that active AI Advisor endpoints (/advisor, /api/advisor/*) remain fully operational and protected."""
    c, db_file = client
    
    # Unauthenticated /advisor redirects to login
    resp_unauth = c.get('/advisor')
    assert resp_unauth.status_code in [302, 401]
    
    # Unauthenticated /api/advisor/chat rejected with 401
    resp_chat_unauth = c.post('/api/advisor/chat', json={"message": "Halo AI"})
    assert resp_chat_unauth.status_code == 401
    
    # Authenticated user can access /advisor page
    user = _login_user(c)
    resp_advisor = c.get('/advisor')
    assert resp_advisor.status_code == 200
    assert b"AI Portfolio Advisor" in resp_advisor.data or b"advisor" in resp_advisor.data.lower()
    
    # Authenticated user can get quota
    resp_quota = c.get('/api/advisor/quota')
    assert resp_quota.status_code == 200
    data_quota = resp_quota.get_json()
    assert data_quota.get("status") == "SUCCESS"
    assert "rate_limit_info" in data_quota
    assert data_quota["rate_limit_info"]["max_quota"] == 10


def test_all_active_routes_render_cleanly_without_legacy_references(client):
    """Test that all active application routes render successfully and have no dead references."""
    c, db_file = client
    _login_user(c)
    
    routes = [
        '/',
        '/analysis',
        '/market-intelligence',
        '/login',
        '/portfolio',
        '/profile',
        '/watchlist',
        '/advisor',
        '/risk'
    ]
    
    for route in routes:
        resp = c.get(route)
        assert resp.status_code in [200, 302], f"Route {route} failed with status {resp.status_code}"
        if resp.status_code == 200:
            html_text = resp.data.decode('utf-8', errors='ignore')
            assert '/api/ai-assistant' not in html_text, f"Route {route} contains dead reference to /api/ai-assistant"
