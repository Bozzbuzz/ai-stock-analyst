"""
Database Connection & Initialization Helper (SQLite)
Integrates auth database with W-V10 Portfolio Core schema tables.
"""

import os
import sqlite3
import logging

logger = logging.getLogger("database.db")

DB_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
DB_PATH = os.path.join(DB_DIR, "users.db")
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "schema.sql")


def get_db_connection(db_path=None):
    """Establishes and returns a SQLite database connection with row_factory enabled."""
    target_path = db_path or DB_PATH
    target_dir = os.path.dirname(target_path)
    if target_dir:
        os.makedirs(target_dir, exist_ok=True)
    conn = sqlite3.connect(target_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_portfolio_db(db_path=None):
    """Initializes the SQLite database with schema.sql definitions."""
    conn = get_db_connection(db_path)
    cursor = conn.cursor()

    if os.path.exists(SCHEMA_PATH):
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            sql_script = f.read()
        cursor.executescript(sql_script)
        conn.commit()

        # Ensure users table exists for foreign keys and multi-user isolation
        try:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE,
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
            conn.commit()
        except sqlite3.OperationalError:
            pass

        # W-V18: Non-destructive column migration for DBs created before last_valued_at existed.
        # ALTER TABLE ADD COLUMN is safe/idempotent here since sqlite3 raises OperationalError
        # (caught below) if the column is already present; no existing data is touched.
        try:
            cursor.execute("ALTER TABLE holdings ADD COLUMN last_valued_at TEXT")
            conn.commit()
        except sqlite3.OperationalError:
            pass

        # W-V20: Non-destructive column migration for custom_annual_growth_rate
        try:
            cursor.execute("ALTER TABLE holdings ADD COLUMN custom_annual_growth_rate REAL")
            conn.commit()
        except sqlite3.OperationalError:
            pass

        # W-V29: Audit log table creation (idempotent via CREATE TABLE IF NOT EXISTS in schema.sql)
        # Table is created in schema.sql, this just verifies it exists
        try:
            cursor.execute("SELECT COUNT(*) FROM audit_log")
        except sqlite3.OperationalError:
            logger.warning("audit_log table does not exist; ensure schema.sql is up to date")

        # W-V31: Market Benchmarks table verification
        try:
            cursor.execute("SELECT COUNT(*) FROM benchmarks")
        except sqlite3.OperationalError:
            logger.warning("benchmarks table does not exist; ensure schema.sql is up to date")

        # Seed macro_indicators table if empty
        try:
            cursor.execute("SELECT COUNT(*) FROM macro_indicators")
            if cursor.fetchone()[0] == 0:
                cursor.execute("""
                    INSERT INTO macro_indicators (indicator_code, indicator_name, value, unit, effective_date, source)
                    VALUES 
                    ('BI_RATE', 'BI-Rate (7-Day Reverse Repo)', 6.25, '%', '2026-08-01', 'Bank Indonesia (RDG Official Baseline)'),
                    ('INFLATION_YOY', 'Inflasi IHK (YoY)', 2.12, '%', '2026-08-01', 'BPS (Indeks Harga Konsumen)'),
                    ('USD_IDR', 'Kurs USD / IDR', 17740.0, 'IDR', '2026-08-20', 'yfinance (USDIDR=X)')
                """)
                conn.commit()
        except Exception as e:
            logger.warning(f"Error seeding macro_indicators: {e}")

        logger.info("Portfolio Core database schema initialized successfully.")
    else:
        logger.error(f"Schema file not found at {SCHEMA_PATH}")

    conn.close()

