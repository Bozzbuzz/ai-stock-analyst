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
        logger.info("Portfolio Core database schema initialized successfully.")
    else:
        logger.error(f"Schema file not found at {SCHEMA_PATH}")

    conn.close()
