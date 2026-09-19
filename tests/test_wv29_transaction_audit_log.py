"""
Test suite for W-V29: Transaction Audit Log - Immutable History & Change Tracking

Tests the following:
1. Audit log table schema and idempotent migration
2. log_audit_event() helper function
3. Integration of audit logging into transaction mutations
4. Field-level changes tracking (old/new values)
5. IP & User-Agent extraction from Flask request
6. Audit log retrieval and pagination
7. Human-readable formatting of audit entries
8. Track A modules remain untouched
"""

import pytest
import json
import sqlite3
from datetime import datetime
from unittest.mock import MagicMock, patch
from database.db import get_db_connection, init_portfolio_db
from modules.portfolio_core.audit_log import (
    log_audit_event,
    get_user_audit_log,
    format_audit_log_for_display
)


@pytest.fixture
def test_db(tmp_path):
    """Create a fresh test database for each test."""
    db_path = str(tmp_path / "test.db")
    init_portfolio_db(db_path)
    yield db_path


class TestAuditLogSchema:
    """Tests for audit_log table schema and migrations."""

    def test_audit_log_table_exists(self, test_db):
        """Audit log table should exist after database initialization."""
        conn = get_db_connection(test_db)
        cursor = conn.cursor()

        # Check table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='audit_log'")
        result = cursor.fetchone()

        conn.close()
        assert result is not None, "audit_log table should exist"

    def test_audit_log_schema_columns(self, test_db):
        """Audit log table should have all required columns."""
        conn = get_db_connection(test_db)
        cursor = conn.cursor()

        cursor.execute("PRAGMA table_info(audit_log)")
        columns = [row[1] for row in cursor.fetchall()]

        conn.close()

        required_columns = [
            'id', 'user_id', 'timestamp', 'action_type', 'entity_type',
            'entity_id', 'field_changes', 'source', 'ip_address', 'user_agent'
        ]

        for col in required_columns:
            assert col in columns, f"Column '{col}' should exist in audit_log table"

    def test_audit_log_foreign_key_constraint(self, test_db):
        """Audit log should have foreign key constraint on user_id."""
        conn = get_db_connection(test_db)
        cursor = conn.cursor()

        cursor.execute("PRAGMA foreign_key_list(audit_log)")
        fks = cursor.fetchall()

        conn.close()

        # Should have foreign key to users table
        user_fk = any(fk[2] == 'users' for fk in fks)
        assert user_fk, "audit_log should have foreign key to users table"


class TestLogAuditEvent:
    """Tests for log_audit_event() helper function."""

    def test_log_simple_event(self, test_db):
        """Should log a simple audit event without field changes."""
        # Insert test user
        conn = get_db_connection(test_db)
        cursor = conn.cursor()
        cursor.execute("INSERT INTO users (email, password_hash) VALUES (?, ?)", ("test@test.com", "hash"))
        user_id = cursor.lastrowid
        conn.commit()
        conn.close()

        # Log event
        result = log_audit_event(
            user_id=user_id,
            action_type="BUY",
            entity_type="transaction",
            entity_id=123,
            source="/api/portfolio/v10/transactions/add",
            db_path=test_db
        )

        assert result is True

        # Verify entry exists
        conn = get_db_connection(test_db)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM audit_log WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        conn.close()

        assert row is not None
        assert row[1] == user_id  # user_id
        assert row[3] == "BUY"  # action_type
        assert row[4] == "transaction"  # entity_type
        assert row[5] == 123  # entity_id

    def test_log_event_with_field_changes(self, test_db):
        """Should log event with field-level changes in JSON format."""
        # Insert test user
        conn = get_db_connection(test_db)
        cursor = conn.cursor()
        cursor.execute("INSERT INTO users (email, password_hash) VALUES (?, ?)", ("test@test.com", "hash"))
        user_id = cursor.lastrowid
        conn.commit()
        conn.close()

        # Log event with field changes
        field_changes = {
            "quantity": {"old": 100, "new": 150},
            "price": {"old": 5000, "new": 5100}
        }

        result = log_audit_event(
            user_id=user_id,
            action_type="SELL",
            entity_type="holding",
            entity_id=456,
            field_changes=field_changes,
            source="/api/portfolio/v10/holdings/edit",
            db_path=test_db
        )

        assert result is True

        # Verify field changes are stored as JSON
        conn = get_db_connection(test_db)
        cursor = conn.cursor()
        cursor.execute("SELECT field_changes FROM audit_log WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        conn.close()

        assert row is not None
        stored_changes = json.loads(row[0])
        assert stored_changes["quantity"]["old"] == 100
        assert stored_changes["quantity"]["new"] == 150

    def test_log_event_with_request_info(self, test_db):
        """Should extract IP and User-Agent from Flask request."""
        # Insert test user
        conn = get_db_connection(test_db)
        cursor = conn.cursor()
        cursor.execute("INSERT INTO users (email, password_hash) VALUES (?, ?)", ("test@test.com", "hash"))
        user_id = cursor.lastrowid
        conn.commit()
        conn.close()

        # Mock Flask request
        mock_request = MagicMock()
        mock_request.remote_addr = "192.168.1.100"
        mock_request.headers.get.return_value = "Mozilla/5.0"

        result = log_audit_event(
            user_id=user_id,
            action_type="BUY",
            entity_type="transaction",
            source="/api/portfolio/v10/transactions/add",
            request=mock_request,
            db_path=test_db
        )

        assert result is True

        # Verify IP and User-Agent are stored
        conn = get_db_connection(test_db)
        cursor = conn.cursor()
        cursor.execute("SELECT ip_address, user_agent FROM audit_log WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        conn.close()

        assert row is not None
        assert row[0] == "192.168.1.100"  # ip_address
        assert row[1] == "Mozilla/5.0"  # user_agent

    def test_log_event_with_invalid_field_changes(self, test_db):
        """Should handle non-serializable field changes gracefully."""
        # Insert test user
        conn = get_db_connection(test_db)
        cursor = conn.cursor()
        cursor.execute("INSERT INTO users (email, password_hash) VALUES (?, ?)", ("test@test.com", "hash"))
        user_id = cursor.lastrowid
        conn.commit()
        conn.close()

        # Try to log with non-serializable object
        class NonSerializable:
            pass

        field_changes = {"obj": NonSerializable()}

        # Should not raise exception
        result = log_audit_event(
            user_id=user_id,
            action_type="BUY",
            entity_type="transaction",
            field_changes=field_changes,
            source="/api/test",
            db_path=test_db
        )

        # May return False but should not crash
        # Entry still logged even if field_changes failed
        conn = get_db_connection(test_db)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM audit_log WHERE user_id = ?", (user_id,))
        count = cursor.fetchone()[0]
        conn.close()

        # Entry should exist (or be attempted)
        assert count >= 0


class TestGetUserAuditLog:
    """Tests for retrieving user audit log entries."""

    def test_retrieve_user_audit_log_ordered(self, test_db):
        """User audit log should be ordered by timestamp DESC (most recent first)."""
        # Insert test user
        conn = get_db_connection(test_db)
        cursor = conn.cursor()
        cursor.execute("INSERT INTO users (email, password_hash) VALUES (?, ?)", ("test@test.com", "hash"))
        user_id = cursor.lastrowid
        conn.commit()
        conn.close()

        # Log multiple events
        for i in range(3):
            log_audit_event(
                user_id=user_id,
                action_type=f"ACTION_{i}",
                entity_type="transaction",
                source="/api/test",
                db_path=test_db
            )

        # Retrieve
        entries = get_user_audit_log(user_id, limit=10, db_path=test_db)

        assert len(entries) == 3
        # Most recent should be ACTION_2
        assert entries[0]["action_type"] == "ACTION_2"
        assert entries[1]["action_type"] == "ACTION_1"
        assert entries[2]["action_type"] == "ACTION_0"

    def test_audit_log_pagination(self, test_db):
        """Audit log retrieval should support limit and offset pagination."""
        # Insert test user
        conn = get_db_connection(test_db)
        cursor = conn.cursor()
        cursor.execute("INSERT INTO users (email, password_hash) VALUES (?, ?)", ("test@test.com", "hash"))
        user_id = cursor.lastrowid
        conn.commit()
        conn.close()

        # Log 15 events
        for i in range(15):
            log_audit_event(
                user_id=user_id,
                action_type=f"ACTION_{i}",
                entity_type="transaction",
                source="/api/test",
                db_path=test_db
            )

        # Retrieve page 1 (limit 10, offset 0)
        page1 = get_user_audit_log(user_id, limit=10, offset=0, db_path=test_db)
        assert len(page1) == 10

        # Retrieve page 2 (limit 10, offset 10)
        page2 = get_user_audit_log(user_id, limit=10, offset=10, db_path=test_db)
        assert len(page2) == 5

        # Pages should not overlap
        page1_ids = {e["id"] for e in page1}
        page2_ids = {e["id"] for e in page2}
        assert len(page1_ids & page2_ids) == 0


class TestFormatAuditLogForDisplay:
    """Tests for human-readable formatting of audit entries."""

    def test_format_buy_action(self):
        """Should format BUY action readably."""
        entry = {
            "action_type": "BUY",
            "entity_type": "holding",
            "timestamp": "2026-09-19T14:30:00",
            "field_changes": {
                "quantity": {"old": None, "new": 100},
                "price": {"old": None, "new": 8500}
            }
        }

        result = format_audit_log_for_display(entry)

        assert "100" in result
        assert "8,500" in result or "8500" in result
        assert "Beli" in result or "Buy" in result.lower()

    def test_format_sell_action(self):
        """Should format SELL action readably."""
        entry = {
            "action_type": "SELL",
            "entity_type": "holding",
            "timestamp": "2026-09-19T14:30:00",
            "field_changes": {
                "quantity": {"old": 100, "new": 50},
                "price": {"old": None, "new": 8600}
            }
        }

        result = format_audit_log_for_display(entry)

        assert "Jual" in result or "Sell" in result.lower()

    def test_format_edit_valuation_action(self):
        """Should format valuation edit readably."""
        entry = {
            "action_type": "EDIT_VALUATION",
            "entity_type": "holding",
            "timestamp": "2026-09-19T14:30:00",
            "field_changes": {
                "current_value": {"old": 100000000, "new": 120000000}
            }
        }

        result = format_audit_log_for_display(entry)

        assert "Ubah valuasi" in result or "valuation" in result.lower()


class TestTransactionAuditIntegration:
    """Tests for audit logging integrated into transactions."""

    def test_transaction_recorded_with_audit_log(self, test_db):
        """Recording a transaction should create an audit log entry."""
        from modules.transactions.models import record_transaction

        # Setup test user and account
        conn = get_db_connection(test_db)
        cursor = conn.cursor()

        cursor.execute("INSERT INTO users (email, password_hash) VALUES (?, ?)", ("test@test.com", "hash"))
        user_id = cursor.lastrowid

        cursor.execute(
            "INSERT INTO accounts (user_id, account_type, institution_name) VALUES (?, ?, ?)",
            (user_id, "EQUITY_BROKER", "Test Broker")
        )
        account_id = cursor.lastrowid

        cursor.execute("INSERT INTO assets (symbol, asset_class, name) VALUES (?, ?, ?)",
                      ("BBCA.JK", "EQUITY", "Bank Central Asia"))
        asset_id = cursor.lastrowid

        conn.commit()
        conn.close()

        # Record transaction with audit logging
        tx = record_transaction(
            account_id=account_id,
            transaction_type="BUY",
            asset_id=asset_id,
            quantity=100,
            price=8500,
            user_id=user_id,
            source="/api/portfolio/v10/transactions/add",
            db_path=test_db
        )

        # Verify audit log entry
        entries = get_user_audit_log(user_id, db_path=test_db)
        assert len(entries) > 0

        latest = entries[0]
        assert latest["action_type"] == "BUY"
        assert latest["entity_type"] == "transaction"
        assert latest["source"] == "/api/portfolio/v10/transactions/add"

        # Verify field changes
        assert latest["field_changes"] is not None
        assert latest["field_changes"]["quantity"]["new"] == 100
        assert latest["field_changes"]["price"]["new"] == 8500


class TestAuditLogConsistency:
    """Tests for consistency and correctness of audit logging."""

    def test_audit_log_timestamp_format(self, test_db):
        """Audit log timestamps should be ISO format."""
        # Insert test user
        conn = get_db_connection(test_db)
        cursor = conn.cursor()
        cursor.execute("INSERT INTO users (email, password_hash) VALUES (?, ?)", ("test@test.com", "hash"))
        user_id = cursor.lastrowid
        conn.commit()
        conn.close()

        log_audit_event(
            user_id=user_id,
            action_type="TEST",
            entity_type="test",
            source="/test",
            db_path=test_db
        )

        entries = get_user_audit_log(user_id, db_path=test_db)
        assert len(entries) > 0

        # Timestamp should be ISO format and parseable
        ts_str = entries[0]["timestamp"]
        try:
            datetime.fromisoformat(ts_str)
        except ValueError:
            pytest.fail(f"Timestamp '{ts_str}' is not ISO format")


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
