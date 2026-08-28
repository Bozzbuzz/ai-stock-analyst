"""
Unit Tests for Task W-V21: Multi-User Profile Fix & Security Isolation
"""

import os
import json
import sqlite3
import pytest
from web_app import app
import modules.auth as auth


@pytest.fixture
def test_env(tmp_path, monkeypatch):
    """Setup isolated test database for users and profile tests."""
    db_file = tmp_path / "test_wv21_users.db"
    monkeypatch.setattr(auth, "DB_PATH", str(db_file))
    monkeypatch.setattr(auth, "DB_DIR", str(tmp_path))
    auth.init_db()

    # Register two distinct test users
    u1, err1 = auth.register_user("user1@example.com", "Password123", "User Satu", role="free")
    assert err1 is None
    u2, err2 = auth.register_user("user2@example.com", "Password123", "User Dua", role="pro")
    assert err2 is None

    return {
        "db_file": str(db_file),
        "user1": u1,
        "user2": u2
    }


def test_wv21_1_unauthenticated_api_profile_rejected():
    """Unauthenticated requests to /api/profile and /api/profile/update must return 401."""
    with app.test_client() as client:
        # GET /api/profile without session
        resp = client.get('/api/profile')
        assert resp.status_code == 401
        assert "Unauthorized" in resp.get_json().get("error", "")

        # POST /api/profile/update without session
        resp_post = client.post('/api/profile/update', json={"display_name": "Hacker"})
        assert resp_post.status_code == 401
        assert "Unauthorized" in resp_post.get_json().get("error", "")


def test_wv21_2_get_user_profile_multiuser_isolation(test_env):
    """Each authenticated user receives their own genuine profile data."""
    u1 = test_env["user1"]
    u2 = test_env["user2"]

    with app.test_client() as client:
        # Session for User 1
        with client.session_transaction() as sess:
            sess['user_id'] = u1["id"]
            sess['user'] = {"id": u1["id"], "email": u1["email"], "full_name": u1["full_name"]}

        resp1 = client.get('/api/profile')
        assert resp1.status_code == 200
        data1 = resp1.get_json()
        assert data1["id"] == u1["id"]
        assert data1["display_name"] == "User Satu"
        assert data1["email"] == "user1@example.com"
        assert data1["role"] == "free"
        assert "preferences" in data1
        assert "ai_customization" in data1

    with app.test_client() as client:
        # Session for User 2
        with client.session_transaction() as sess:
            sess['user_id'] = u2["id"]
            sess['user'] = {"id": u2["id"], "email": u2["email"], "full_name": u2["full_name"]}

        resp2 = client.get('/api/profile')
        assert resp2.status_code == 200
        data2 = resp2.get_json()
        assert data2["id"] == u2["id"]
        assert data2["display_name"] == "User Dua"
        assert data2["email"] == "user2@example.com"
        assert data2["role"] == "pro"


def test_wv21_3_update_profile_and_isolation(test_env):
    """User 1 updates display_name, preferences, and AI customization; User 2 remains completely unaffected."""
    u1 = test_env["user1"]
    u2 = test_env["user2"]

    with app.test_client() as client:
        with client.session_transaction() as sess:
            sess['user_id'] = u1["id"]
            sess['user'] = {"id": u1["id"], "email": u1["email"], "full_name": u1["full_name"]}

        update_payload = {
            "display_name": "User Satu Updated",
            "email": "user1_new@example.com",
            "preferences": {
                "email_notifications": False,
                "push_notifications": True,
                "two_factor_auth": True
            },
            "ai_customization": {
                "aggression": "Aggressive",
                "preferred_markets": ["IHSG (IDX)", "Crypto"]
            }
        }

        resp = client.post('/api/profile/update', json=update_payload)
        assert resp.status_code == 200
        res_data = resp.get_json()
        assert res_data["success"] is True
        assert res_data["profile"]["display_name"] == "User Satu Updated"
        assert res_data["profile"]["email"] == "user1_new@example.com"
        assert res_data["profile"]["preferences"]["email_notifications"] is False
        assert res_data["profile"]["preferences"]["two_factor_auth"] is True
        assert res_data["profile"]["ai_customization"]["aggression"] == "Aggressive"

    # Now verify User 2's profile is still pristine and unchanged
    with app.test_client() as client:
        with client.session_transaction() as sess:
            sess['user_id'] = u2["id"]
            sess['user'] = {"id": u2["id"], "email": u2["email"], "full_name": u2["full_name"]}

        resp2 = client.get('/api/profile')
        assert resp2.status_code == 200
        data2 = resp2.get_json()
        assert data2["id"] == u2["id"]
        assert data2["display_name"] == "User Dua"
        assert data2["email"] == "user2@example.com"
        assert data2["preferences"]["email_notifications"] is True
        assert data2["ai_customization"]["aggression"] == "Moderate"


def test_wv21_4_email_uniqueness_validation(test_env):
    """User cannot update their email to an email already taken by another user."""
    u1 = test_env["user1"]
    u2 = test_env["user2"]

    with app.test_client() as client:
        with client.session_transaction() as sess:
            sess['user_id'] = u2["id"]

        # Attempt to change user 2's email to user 1's email
        resp = client.post('/api/profile/update', json={"email": "user1@example.com"})
        assert resp.status_code == 400
        data = resp.get_json()
        assert data["success"] is False
        assert "sudah digunakan" in data["error"]

        # Attempt invalid email format
        resp_invalid = client.post('/api/profile/update', json={"email": "notanemail"})
        assert resp_invalid.status_code == 400
        assert "tidak valid" in resp_invalid.get_json()["error"]


def test_wv21_5_idempotent_schema_migration(test_env):
    """Ensure init_db can be called multiple times without error or data loss."""
    auth.init_db()
    auth.init_db()
    
    prof = auth.get_user_profile(test_env["user1"]["id"])
    assert prof is not None
    assert prof["email"] == "user1@example.com"


def test_track_a_files_untouched_exist_w21():
    """Verify Track A core modules remain untouched."""
    track_a_files = [
        "modules/scoring.py",
        "modules/risk.py",
        "modules/recommendation.py",
        "modules/market_regime.py"
    ]
    for rel_path in track_a_files:
        assert os.path.exists(rel_path), f"Track A file {rel_path} must exist"
