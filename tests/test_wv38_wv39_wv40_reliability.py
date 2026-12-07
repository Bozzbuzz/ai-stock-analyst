"""
W-V38, W-V39, W-V40: Reliability Improvements Tests

Tests for:
- Error handling framework
- Type safety improvements
- Comprehensive logging
"""

import pytest
import logging
from modules.exceptions import (
    ValidationError,
    ScoringError,
    RecommendationError,
    DataQualityError,
    AIStockAnalystException,
)
from modules.error_handler import (
    safe_get,
    validate_required_fields,
    validate_range,
    ensure_numeric,
    ensure_positive,
    ensure_in_range,
    handle_errors,
    validate_input,
)
from modules.logging_utils import (
    setup_logging,
    get_logger,
    log_with_context,
    track_performance,
    audit_log,
)


# ============================================================================
# W-V38: Error Handling Tests
# ============================================================================

class TestErrorHandling:
    """Test custom exception classes and error handling."""

    def test_validation_error_creation(self):
        """Test ValidationError initialization."""
        error = ValidationError("Test error", code="TEST", details={'key': 'value'})
        assert error.message == "Test error"
        assert error.code == "TEST"
        assert error.details == {'key': 'value'}

    def test_error_to_dict(self):
        """Test exception to_dict conversion."""
        error = ValidationError("Test", details={'field': 'email'})
        result = error.to_dict()
        assert result['error'] == 'ValidationError'
        assert result['message'] == 'Test'
        assert result['details']['field'] == 'email'

    def test_safe_get_missing_key(self):
        """Test safe_get with missing key."""
        data = {'name': 'John'}
        result = safe_get(data, 'age', default=None)
        assert result is None

    def test_safe_get_existing_key(self):
        """Test safe_get with existing key."""
        data = {'name': 'John', 'age': 30}
        result = safe_get(data, 'age')
        assert result == 30

    def test_safe_get_type_validation_pass(self):
        """Test safe_get with correct type."""
        data = {'price': 100.50}
        result = safe_get(data, 'price', expected_type=float)
        assert result == 100.50

    def test_safe_get_type_validation_fail(self):
        """Test safe_get with wrong type."""
        data = {'price': '100.50'}
        with pytest.raises(ValidationError) as exc_info:
            safe_get(data, 'price', expected_type=float)
        assert 'float' in str(exc_info.value.message)

    def test_validate_required_fields_pass(self):
        """Test validate_required_fields success."""
        data = {'name': 'John', 'email': 'john@example.com'}
        validate_required_fields(data, ['name', 'email'])  # Should not raise

    def test_validate_required_fields_missing(self):
        """Test validate_required_fields with missing fields."""
        data = {'name': 'John'}
        with pytest.raises(ValidationError) as exc_info:
            validate_required_fields(data, ['name', 'email'])
        assert 'email' in str(exc_info.value.message)

    def test_validate_range_pass(self):
        """Test validate_range success."""
        validate_range(50, 0, 100, 'score')  # Should not raise

    def test_validate_range_fail_too_low(self):
        """Test validate_range below minimum."""
        with pytest.raises(ValidationError):
            validate_range(-10, 0, 100, 'score')

    def test_validate_range_fail_too_high(self):
        """Test validate_range above maximum."""
        with pytest.raises(ValidationError):
            validate_range(150, 0, 100, 'score')

    def test_ensure_numeric_pass(self):
        """Test ensure_numeric with valid numbers."""
        assert ensure_numeric(42) == 42
        assert ensure_numeric(3.14) == 3.14

    def test_ensure_numeric_fail(self):
        """Test ensure_numeric with non-numeric."""
        with pytest.raises(ValidationError):
            ensure_numeric("42")

    def test_ensure_positive_pass(self):
        """Test ensure_positive with valid positive."""
        assert ensure_positive(5) == 5
        assert ensure_positive(0.1) == 0.1

    def test_ensure_positive_fail(self):
        """Test ensure_positive with zero or negative."""
        with pytest.raises(ValidationError):
            ensure_positive(0)
        with pytest.raises(ValidationError):
            ensure_positive(-5)

    def test_ensure_in_range_pass(self):
        """Test ensure_in_range success."""
        assert ensure_in_range(50, 0, 100) == 50

    def test_ensure_in_range_fail(self):
        """Test ensure_in_range outside bounds."""
        with pytest.raises(ValidationError):
            ensure_in_range(150, 0, 100)

    def test_handle_errors_decorator_success(self):
        """Test handle_errors decorator with successful call."""
        @handle_errors(logger=get_logger(__name__))
        def safe_func():
            return "success"

        assert safe_func() == "success"

    def test_handle_errors_decorator_raises_validation(self):
        """Test handle_errors decorator with validation error."""
        @handle_errors(logger=get_logger(__name__))
        def risky_func():
            raise ValueError("Invalid input")

        with pytest.raises(ValidationError):
            risky_func()

    def test_handle_errors_decorator_suppress(self):
        """Test handle_errors decorator with suppress_errors."""
        @handle_errors(logger=get_logger(__name__), default_return=None, suppress_errors=True)
        def risky_func():
            raise ValueError("Invalid input")

        result = risky_func()
        assert result is None


# ============================================================================
# W-V39: Type Safety Tests
# ============================================================================

class TestTypeSafety:
    """Test type validation and safety."""

    def test_validate_input_decorator(self):
        """Test validate_input decorator."""
        @validate_input(required_fields=['ticker', 'price'])
        def analyze(data):
            return data['ticker']

        # Should succeed
        result = analyze({'ticker': 'BBCA', 'price': 100.0})
        assert result == 'BBCA'

        # Should fail - missing required field
        with pytest.raises(ValidationError):
            analyze({'ticker': 'BBCA'})

    def test_validate_input_field_types(self):
        """Test validate_input with field type checking."""
        @validate_input(field_types={'price': float, 'quantity': int})
        def buy_stock(data):
            return data

        # Should succeed
        result = buy_stock({'price': 100.0, 'quantity': 10})
        assert result['price'] == 100.0

        # Should fail - wrong type
        with pytest.raises(ValidationError):
            buy_stock({'price': '100.0', 'quantity': 10})


# ============================================================================
# W-V40: Logging Tests
# ============================================================================

class TestLogging:
    """Test logging infrastructure."""

    def test_setup_logging(self, caplog):
        """Test logging setup."""
        logger = setup_logging(log_level='INFO')
        assert logger is not None

    def test_get_logger(self):
        """Test getting a logger instance."""
        logger = get_logger('test_module')
        assert logger.name == 'test_module'

    def test_log_with_context(self, caplog):
        """Test logging with additional context."""
        logger = get_logger(__name__)
        with caplog.at_level(logging.INFO):
            log_with_context(
                logger, 'INFO', 'Test message',
                user_id='user123', action='test'
            )
        # Verify log was recorded (exact format depends on JSON formatting)
        assert len(caplog.records) > 0

    def test_track_performance_decorator(self, caplog):
        """Test performance tracking decorator."""
        logger = get_logger(__name__)

        @track_performance(logger, "test_operation")
        def slow_operation():
            return "result"

        with caplog.at_level(logging.INFO):
            result = slow_operation()

        assert result == "result"
        # Verify performance tracking logged
        assert any('completed successfully' in record.message for record in caplog.records)

    def test_track_performance_decorator_error(self, caplog):
        """Test performance tracking with error."""
        logger = get_logger(__name__)

        @track_performance(logger, "failing_operation")
        def failing_operation():
            raise ValueError("Test error")

        with caplog.at_level(logging.ERROR):
            with pytest.raises(ValueError):
                failing_operation()

        # Verify error was logged
        assert any('failed' in record.message for record in caplog.records)

    def test_audit_log(self, caplog):
        """Test audit logging."""
        logger = get_logger(__name__)
        with caplog.at_level(logging.INFO):
            audit_log(
                logger,
                action='RECOMMEND_BUY',
                user_id='user123',
                ticker='BBCA',
                score=85,
                recommendation='STRONG_BUY'
            )

        # Verify audit log was created
        assert any('AUDIT' in record.message for record in caplog.records)


# ============================================================================
# Integration Tests
# ============================================================================

class TestIntegration:
    """Integration tests combining error handling, types, and logging."""

    def test_full_error_handling_flow(self):
        """Test complete error handling flow."""
        logger = get_logger(__name__)

        @handle_errors(logger=logger)
        @validate_input(
            required_fields=['ticker', 'price'],
            field_types={'price': float}
        )
        def analyze_stock(data):
            ticker = safe_get(data, 'ticker', expected_type=str)
            price = safe_get(data, 'price', expected_type=float)
            ensure_positive(price, 'price')
            return f"Analyzed {ticker} at ${price}"

        # Success case
        result = analyze_stock({'ticker': 'BBCA', 'price': 5000.0})
        assert 'BBCA' in result

        # Error case - missing field
        with pytest.raises(ValidationError):
            analyze_stock({'ticker': 'BBCA'})

        # Error case - negative price
        with pytest.raises(ValidationError):
            analyze_stock({'ticker': 'BBCA', 'price': -100.0})
