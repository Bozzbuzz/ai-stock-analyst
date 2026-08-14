"""
Unit tests for modules/auth.py
Tests registration, validation, brute force lockout, email verification, and password reset.
"""

import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from modules import auth


@pytest.fixture(autouse=True)
def setup_test_db(tmp_path, monkeypatch):
    """Use a temporary SQLite database file for tests."""
    db_file = tmp_path / "test_users.db"
    monkeypatch.setattr(auth, "DB_PATH", str(db_file))
    monkeypatch.setattr(auth, "DB_DIR", str(tmp_path))
    auth.init_db()


def test_register_user_success():
    user, err = auth.register_user("test@example.com", "Password123", "Test User")
    assert err is None
    assert user is not None
    assert user["email"] == "test@example.com"
    assert user["role"] == "free"
    assert user["email_verified"] == 0
    assert len(user["verification_code"]) == 6


def test_register_user_validation_failures():
    # Invalid email
    user, err = auth.register_user("notanemail", "Password123")
    assert err == "Format email tidak valid."

    # Short password
    user, err = auth.register_user("valid@example.com", "Pass1")
    assert err == "Password minimal 8 karakter."

    # Letters only (no digits)
    user, err = auth.register_user("valid@example.com", "PasswordOnly")
    assert err == "Password harus mengombinasikan huruf dan angka."

    # Duplicate email
    user1, err1 = auth.register_user("dup@example.com", "Password123")
    assert err1 is None
    user2, err2 = auth.register_user("dup@example.com", "Password123")
    assert "sudah terdaftar" in err2


def test_authentication_and_lockout():
    email = "auth@example.com"
    password = "MySecurePassword1"
    auth.register_user(email, password)

    # Failed login attempts
    for i in range(4):
        u, err = auth.authenticate_user(email, "WrongPass1")
        assert u is None
        assert "Sisa percobaan" in err

    # 5th failed attempt triggers lockout
    u, err = auth.authenticate_user(email, "WrongPass1")
    assert u is None
    assert "dikunci sementara" in err

    # Lockout blocks even correct password
    u, err = auth.authenticate_user(email, password)
    assert u is None
    assert "Akun terkunci sementara" in err


def test_email_verification():
    email = "verify@example.com"
    user, _ = auth.register_user(email, "Password123")
    code = user["verification_code"]

    # Wrong code
    success, msg = auth.verify_email_code(email, "000000")
    assert not success

    # Correct code
    success, msg = auth.verify_email_code(email, code)
    assert success

    # Verify updated status
    updated_user = auth.get_user_by_email(email)
    assert updated_user["email_verified"] == 1


def test_password_reset_flow():
    email = "reset@example.com"
    auth.register_user(email, "OldPassword123")

    # Generate reset token
    token, err = auth.create_forgot_password_token(email)
    assert err is None
    assert token is not None

    # Reset with short password
    ok, msg = auth.reset_password_with_token(token, "Short1")
    assert not ok

    # Reset with valid password
    ok, msg = auth.reset_password_with_token(token, "NewPassword456")
    assert ok

    # Authenticate with new password
    user, err = auth.authenticate_user(email, "NewPassword456")
    assert user is not None
    assert err is None


def test_google_oauth_upsert():
    user = auth.upsert_google_user("googleuser@gmail.com", "Google Account")
    assert user["email"] == "googleuser@gmail.com"
    assert user["provider"] == "google"
    assert user["email_verified"] == 1
    assert user["role"] == "free"
