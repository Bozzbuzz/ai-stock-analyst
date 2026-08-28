"""
Authentication & User Management Module
Supports SQLite user storage, password hashing, brute-force protection,
email verification code generation, password reset tokens, and role/tier handling.
"""

import os
import sqlite3
import json
import secrets
import logging
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash, check_password_hash

logger = logging.getLogger("auth")

DB_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
DB_PATH = os.path.join(DB_DIR, "users.db")


def get_db_connection():
    """Establishes and returns a database connection."""
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initializes the SQLite users database schema."""
    conn = get_db_connection()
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

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_watchlist (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            ticker TEXT NOT NULL,
            added_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            UNIQUE(user_id, ticker)
        );
    """)

    # Non-destructive idempotent migrations for user profile preferences and AI customization
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN preferences TEXT")
    except sqlite3.OperationalError:
        pass

    try:
        cursor.execute("ALTER TABLE users ADD COLUMN ai_customization TEXT")
    except sqlite3.OperationalError:
        pass

    conn.commit()
    conn.close()
    logger.info("Users and user_watchlist database schema verified/created successfully.")


def hash_password(password: str) -> str:
    """Generates a secure PBKDF2/SHA256 password hash."""
    return generate_password_hash(password, method="scrypt" if hasattr(generate_password_hash, "scrypt") else "pbkdf2:sha256")


def verify_password(password: str, password_hash: str) -> bool:
    """Verifies password against stored hash."""
    if not password_hash:
        return False
    return check_password_hash(password_hash, password)


def get_user_by_email(email: str):
    """Fetches user record by email address."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE LOWER(email) = LOWER(?)", (email.strip(),))
    user = cursor.fetchone()
    conn.close()
    return dict(user) if user else None


def get_user_by_id(user_id: int):
    """Fetches user record by ID."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    user = cursor.fetchone()
    conn.close()
    return dict(user) if user else None


def register_user(email: str, password: str, full_name: str = "", role: str = "free"):
    """
    Registers a new user account with Email + Password.
    Generates a 6-digit verification code.
    Returns (user_dict, error_message).
    """
    email_clean = email.strip().lower()
    if not email_clean or "@" not in email_clean:
        return None, "Format email tidak valid."

    if len(password) < 8:
        return None, "Password minimal 8 karakter."

    # Check for letter + number combination
    has_letter = any(c.isalpha() for c in password)
    has_digit = any(c.isdigit() for c in password)
    if not (has_letter and has_digit):
        return None, "Password harus mengombinasikan huruf dan angka."

    existing = get_user_by_email(email_clean)
    if existing:
        return None, "Email sudah terdaftar. Silakan login atau gunakan email lain."

    pass_hash = hash_password(password)
    verification_code = f"{secrets.randbelow(900000) + 100000:06d}"
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO users (email, password_hash, full_name, provider, role, email_verified, verification_code, created_at)
        VALUES (?, ?, ?, 'email', ?, 0, ?, ?)
    """, (email_clean, pass_hash, full_name.strip() or email_clean.split("@")[0].capitalize(), role, verification_code, datetime.now().isoformat()))
    
    user_id = cursor.lastrowid
    conn.commit()
    conn.close()

    new_user = get_user_by_id(user_id)
    logger.info(f"User successfully registered: {email_clean} (ID: {user_id})")
    return new_user, None


def authenticate_user(email: str, password: str):
    """
    Authenticates a user by email and password.
    Includes brute-force protection (lockout after 5 failed attempts for 15 minutes).
    Returns (user_dict, error_message).
    """
    email_clean = email.strip().lower()
    user = get_user_by_email(email_clean)
    
    if not user:
        return None, "Email atau password salah."

    now_iso = datetime.now().isoformat()

    # Check if account is currently locked out
    if user.get("locked_until") and user["locked_until"] > now_iso:
        lock_dt = datetime.fromisoformat(user["locked_until"])
        mins_remaining = int((lock_dt - datetime.now()).total_seconds() / 60) + 1
        return None, f"Akun terkunci sementara karena terlalu banyak percobaan gagal. Coba lagi dalam {mins_remaining} menit."

    if not user.get("password_hash"):
        return None, "Akun ini didaftarkan via Google Sign-In. Silakan login dengan Google."

    if not verify_password(password, user["password_hash"]):
        # Increment failed attempts
        failed = user.get("failed_attempts", 0) + 1
        conn = get_db_connection()
        cursor = conn.cursor()
        
        if failed >= 5:
            locked_until = (datetime.now() + timedelta(minutes=15)).isoformat()
            cursor.execute("UPDATE users SET failed_attempts = ?, locked_until = ? WHERE id = ?", (failed, locked_until, user["id"]))
            conn.commit()
            conn.close()
            logger.warning(f"User {email_clean} locked out due to 5 consecutive failed login attempts.")
            return None, "Percobaan login gagal 5 kali. Akun Anda dikunci sementara selama 15 menit."
        else:
            cursor.execute("UPDATE users SET failed_attempts = ? WHERE id = ?", (failed, user["id"]))
            conn.commit()
            conn.close()
            attempts_left = 5 - failed
            return None, f"Email atau password salah. Sisa percobaan: {attempts_left}"

    # Successful authentication
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE users SET failed_attempts = 0, locked_until = NULL, last_login_at = ? WHERE id = ?
    """, (now_iso, user["id"]))
    conn.commit()
    conn.close()

    updated_user = get_user_by_id(user["id"])
    logger.info(f"User successfully logged in: {email_clean}")
    return updated_user, None


def verify_email_code(email: str, code: str):
    """
    Verifies user's email address using the 6-digit code.
    Returns (success_bool, message).
    """
    email_clean = email.strip().lower()
    user = get_user_by_email(email_clean)
    if not user:
        return False, "User tidak ditemukan."

    if user.get("email_verified") == 1:
        return True, "Email sudah terverifikasi sebelumnya."

    if user.get("verification_code") != code.strip():
        return False, "Kode verifikasi tidak cocok."

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET email_verified = 1, verification_code = NULL WHERE id = ?", (user["id"],))
    conn.commit()
    conn.close()

    logger.info(f"Email verified for user: {email_clean}")
    return True, "Email berhasil diverifikasi! Silakan login."


def create_forgot_password_token(email: str):
    """
    Generates a 60-minute password reset token for the given email.
    Returns (token, error_message).
    """
    email_clean = email.strip().lower()
    user = get_user_by_email(email_clean)
    if not user:
        return None, "Email tidak terdaftar."

    token = secrets.token_urlsafe(32)
    expires = (datetime.now() + timedelta(minutes=60)).isoformat()

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET reset_token = ?, reset_token_expires = ? WHERE id = ?", (token, expires, user["id"]))
    conn.commit()
    conn.close()

    logger.info(f"Password reset token created for user: {email_clean}")
    return token, None


def reset_password_with_token(token: str, new_password: str):
    """
    Resets user password using a valid reset token.
    Returns (success_bool, message).
    """
    if len(new_password) < 8:
        return False, "Password baru minimal 8 karakter."

    has_letter = any(c.isalpha() for c in new_password)
    has_digit = any(c.isdigit() for c in new_password)
    if not (has_letter and has_digit):
        return False, "Password baru harus mengombinasikan huruf dan angka."

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE reset_token = ?", (token.strip(),))
    user = cursor.fetchone()

    if not user:
        conn.close()
        return False, "Token reset password tidak valid atau sudah kedaluwarsa."

    user_dict = dict(user)
    now_iso = datetime.now().isoformat()

    if not user_dict.get("reset_token_expires") or user_dict["reset_token_expires"] < now_iso:
        conn.close()
        return False, "Token reset password sudah kedaluwarsa."

    new_hash = hash_password(new_password)
    cursor.execute("""
        UPDATE users SET password_hash = ?, reset_token = NULL, reset_token_expires = NULL, failed_attempts = 0, locked_until = NULL WHERE id = ?
    """, (new_hash, user_dict["id"]))
    conn.commit()
    conn.close()

    logger.info(f"Password reset completed for user ID: {user_dict['id']}")
    return True, "Password berhasil diubah. Silakan login dengan password baru."


def upsert_google_user(email: str, full_name: str = ""):
    """
    Creates or updates a user authenticated via Google OAuth 2.0.
    Google users are automatically email-verified.
    Returns user_dict.
    """
    email_clean = email.strip().lower()
    user = get_user_by_email(email_clean)
    now_iso = datetime.now().isoformat()

    conn = get_db_connection()
    cursor = conn.cursor()

    if user:
        cursor.execute("""
            UPDATE users SET provider = 'google', email_verified = 1, last_login_at = ? WHERE id = ?
        """, (now_iso, user["id"]))
        conn.commit()
        conn.close()
        logger.info(f"Google OAuth user updated/logged in: {email_clean}")
        return get_user_by_id(user["id"])
    else:
        name = full_name.strip() or email_clean.split("@")[0].capitalize()
        cursor.execute("""
            INSERT INTO users (email, full_name, provider, role, email_verified, created_at, last_login_at)
            VALUES (?, ?, 'google', 'free', 1, ?, ?)
        """, (email_clean, name, now_iso, now_iso))
        user_id = cursor.lastrowid
        conn.commit()
        conn.close()
        logger.info(f"Google OAuth user created: {email_clean} (ID: {user_id})")
        return get_user_by_id(user_id)


def get_user_watchlist(user_id: int) -> list:
    """Fetches list of watchlist tickers for a specific user. Seeds defaults if empty."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT ticker FROM user_watchlist WHERE user_id = ? ORDER BY id ASC", (user_id,))
    rows = cursor.fetchall()
    tickers = [row["ticker"] for row in rows]
    
    if not tickers:
        default_tickers = ["BBCA.JK", "BBRI.JK", "BMRI.JK", "TLKM.JK", "ASII.JK", "ADRO.JK"]
        for t in default_tickers:
            cursor.execute("INSERT OR IGNORE INTO user_watchlist (user_id, ticker) VALUES (?, ?)", (user_id, t))
        conn.commit()
        tickers = default_tickers

    conn.close()
    return tickers


def add_user_watchlist(user_id: int, ticker_input: str) -> dict:
    """Adds a ticker to user's personal watchlist."""
    ticker = ticker_input.strip().upper()
    if not ticker.endswith(".JK") and "." not in ticker:
        ticker += ".JK"
        
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT OR IGNORE INTO user_watchlist (user_id, ticker) VALUES (?, ?)", (user_id, ticker))
        conn.commit()
        conn.close()
        return {"status": "success", "message": f"{ticker} ditambahkan ke watchlist pribadi."}
    except Exception as e:
        conn.close()
        return {"status": "error", "message": str(e)}


def remove_user_watchlist(user_id: int, ticker_input: str) -> dict:
    """Removes a ticker from user's personal watchlist."""
    ticker = ticker_input.strip().upper()
    if not ticker.endswith(".JK") and "." not in ticker:
        ticker += ".JK"
        
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM user_watchlist WHERE user_id = ? AND (ticker = ? OR ticker = ?)", (user_id, ticker, ticker.replace(".JK", "")))
    conn.commit()
    conn.close()
    return {"status": "success", "message": f"{ticker} dihapus dari watchlist pribadi."}


DEFAULT_PREFERENCES = {
    "email_notifications": True,
    "push_notifications": True,
    "two_factor_auth": False
}

DEFAULT_AI_CUSTOMIZATION = {
    "aggression": "Moderate",
    "preferred_markets": ["IHSG (IDX)", "NASDAQ", "NYSE", "Crypto", "Forex"]
}


def get_user_profile(user_id: int):
    """
    Fetches user profile including display name, email, role, preferences, and AI customization.
    """
    user = get_user_by_id(user_id)
    if not user:
        return None

    # Parse preferences with defaults
    prefs = dict(DEFAULT_PREFERENCES)
    if user.get("preferences"):
        try:
            saved_prefs = json.loads(user["preferences"])
            if isinstance(saved_prefs, dict):
                prefs.update(saved_prefs)
        except Exception:
            pass

    # Parse AI customization with defaults
    ai_cust = dict(DEFAULT_AI_CUSTOMIZATION)
    if user.get("ai_customization"):
        try:
            saved_ai = json.loads(user["ai_customization"])
            if isinstance(saved_ai, dict):
                ai_cust.update(saved_ai)
        except Exception:
            pass

    role = user.get("role") or "free"
    display_name = user.get("full_name") or (user.get("email", "").split("@")[0].capitalize() if user.get("email") else "User")

    return {
        "id": user["id"],
        "display_name": display_name,
        "email": user["email"],
        "role": role,
        "email_verified": bool(user.get("email_verified")),
        "provider": user.get("provider", "email"),
        "preferences": prefs,
        "ai_customization": ai_cust,
        "created_at": user.get("created_at")
    }


def update_user_profile(user_id: int, data: dict):
    """
    Updates user profile data scoped to the given user_id.
    Validates email uniqueness and formats.
    Returns (updated_profile_dict, error_message).
    """
    user = get_user_by_id(user_id)
    if not user:
        return None, "User tidak ditemukan."

    conn = get_db_connection()
    cursor = conn.cursor()

    # Update display_name (stored in users.full_name)
    if "display_name" in data:
        name = str(data["display_name"]).strip()
        if not name:
            conn.close()
            return None, "Nama tampilan tidak boleh kosong."
        cursor.execute("UPDATE users SET full_name = ? WHERE id = ?", (name, user_id))

    # Update email with uniqueness check
    if "email" in data:
        new_email = str(data["email"]).strip().lower()
        if not new_email or "@" not in new_email:
            conn.close()
            return None, "Format email tidak valid."
        
        cursor.execute("SELECT id FROM users WHERE LOWER(email) = LOWER(?) AND id != ?", (new_email, user_id))
        if cursor.fetchone():
            conn.close()
            return None, "Email sudah digunakan oleh akun lain."
        cursor.execute("UPDATE users SET email = ? WHERE id = ?", (new_email, user_id))

    # Update preferences
    if "preferences" in data and isinstance(data["preferences"], dict):
        current_prefs = dict(DEFAULT_PREFERENCES)
        if user.get("preferences"):
            try:
                saved_prefs = json.loads(user["preferences"])
                if isinstance(saved_prefs, dict):
                    current_prefs.update(saved_prefs)
            except Exception:
                pass
        current_prefs.update(data["preferences"])
        cursor.execute("UPDATE users SET preferences = ? WHERE id = ?", (json.dumps(current_prefs), user_id))

    # Update AI customization
    if "ai_customization" in data and isinstance(data["ai_customization"], dict):
        current_ai = dict(DEFAULT_AI_CUSTOMIZATION)
        if user.get("ai_customization"):
            try:
                saved_ai = json.loads(user["ai_customization"])
                if isinstance(saved_ai, dict):
                    current_ai.update(saved_ai)
            except Exception:
                pass
        current_ai.update(data["ai_customization"])
        cursor.execute("UPDATE users SET ai_customization = ? WHERE id = ?", (json.dumps(current_ai), user_id))

    conn.commit()
    conn.close()

    updated = get_user_profile(user_id)
    logger.info(f"User profile updated for user ID: {user_id}")
    return updated, None


# Auto-initialize database on module import
init_db()
