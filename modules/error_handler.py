"""
W-V38: Error Handling Decorator & Utilities

Provides reusable error handling, validation, and retry logic
for all modules in the system.
"""

from functools import wraps
from typing import Any, Callable, Optional, TypeVar, Union
import logging
from modules.exceptions import (
    AIStockAnalystException,
    ValidationError,
    DataQualityError,
)
from modules.logging_utils import get_logger

T = TypeVar('T')


def safe_get(data: dict, key: str, default: Any = None, expected_type: type = None) -> Any:
    """
    Safely get a value from a dictionary with type validation.

    Args:
        data: Dictionary to get from
        key: Key to retrieve
        default: Default value if key missing
        expected_type: Expected type for validation

    Returns:
        Value from dict or default

    Raises:
        ValidationError: If value type doesn't match expected_type
    """
    if not isinstance(data, dict):
        raise ValidationError(
            f"Expected dict, got {type(data).__name__}",
            details={'data_type': type(data).__name__}
        )

    value = data.get(key, default)

    if value is not None and expected_type is not None:
        if not isinstance(value, expected_type):
            raise ValidationError(
                f"Key '{key}' expected {expected_type.__name__}, got {type(value).__name__}",
                details={
                    'key': key,
                    'expected_type': expected_type.__name__,
                    'actual_type': type(value).__name__,
                    'value': str(value)[:100]
                }
            )

    return value


def validate_required_fields(data: dict, required_fields: list) -> None:
    """
    Validate that all required fields are present and non-null.

    Args:
        data: Dictionary to validate
        required_fields: List of required field names

    Raises:
        ValidationError: If any required field is missing
    """
    if not isinstance(data, dict):
        raise ValidationError("Data must be a dictionary")

    missing_fields = []
    for field in required_fields:
        if field not in data or data[field] is None:
            missing_fields.append(field)

    if missing_fields:
        raise ValidationError(
            f"Missing required fields: {', '.join(missing_fields)}",
            details={'missing_fields': missing_fields}
        )


def validate_range(value: Union[int, float], min_val: Union[int, float],
                   max_val: Union[int, float], field_name: str = "value") -> None:
    """
    Validate that a value is within acceptable range.

    Args:
        value: Value to validate
        min_val: Minimum acceptable value
        max_val: Maximum acceptable value
        field_name: Name of field (for error message)

    Raises:
        ValidationError: If value outside range
    """
    if value < min_val or value > max_val:
        raise ValidationError(
            f"{field_name} must be between {min_val} and {max_val}, got {value}",
            details={
                'field': field_name,
                'value': value,
                'min': min_val,
                'max': max_val
            }
        )


def handle_errors(
    logger: Optional[logging.Logger] = None,
    default_return: Any = None,
    suppress_errors: bool = False
):
    """
    Decorator for comprehensive error handling.

    Args:
        logger: Logger instance to use
        default_return: Value to return on error (if suppress_errors=True)
        suppress_errors: Whether to suppress and return default instead of raising

    Usage:
        @handle_errors(logger=my_logger, default_return=None)
        def risky_operation():
            return do_something()
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        func_logger = logger or get_logger(func.__module__)

        @wraps(func)
        def wrapper(*args, **kwargs) -> T:
            try:
                return func(*args, **kwargs)
            except AIStockAnalystException:
                # Custom exceptions already properly formatted
                raise
            except (ValueError, TypeError, KeyError) as e:
                # Convert common exceptions to validation errors
                error = ValidationError(
                    f"Error in {func.__name__}: {str(e)}",
                    details={
                        'function': func.__name__,
                        'error_type': type(e).__name__,
                        'error_message': str(e)
                    }
                )
                func_logger.error(str(error), exc_info=True)
                if suppress_errors:
                    return default_return
                raise error from e
            except Exception as e:
                # Generic exception handler
                func_logger.error(
                    f"Unexpected error in {func.__name__}: {str(e)}",
                    exc_info=True
                )
                if suppress_errors:
                    return default_return
                raise AIStockAnalystException(
                    f"Unexpected error in {func.__name__}: {str(e)}",
                    details={
                        'function': func.__name__,
                        'error_type': type(e).__name__
                    }
                ) from e
        return wrapper
    return decorator


def validate_input(required_fields: list = None, field_types: dict = None):
    """
    Decorator for input validation.

    Args:
        required_fields: List of required field names in first dict arg
        field_types: Dict of {field_name: expected_type}

    Usage:
        @validate_input(
            required_fields=['ticker', 'price'],
            field_types={'price': float}
        )
        def analyze_stock(data):
            return {}
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Find first dict argument
            data = None
            for arg in args:
                if isinstance(arg, dict):
                    data = arg
                    break

            if data and required_fields:
                validate_required_fields(data, required_fields)

            if data and field_types:
                for field, expected_type in field_types.items():
                    if field in data and data[field] is not None:
                        if not isinstance(data[field], expected_type):
                            raise ValidationError(
                                f"Field '{field}' should be {expected_type.__name__}, "
                                f"got {type(data[field]).__name__}",
                                details={
                                    'field': field,
                                    'expected': expected_type.__name__,
                                    'actual': type(data[field]).__name__
                                }
                            )

            return func(*args, **kwargs)
        return wrapper
    return decorator


def ensure_numeric(value: Any, field_name: str = "value") -> Union[int, float]:
    """
    Ensure a value is numeric (int or float).

    Args:
        value: Value to check
        field_name: Name of field (for error message)

    Returns:
        Numeric value

    Raises:
        ValidationError: If value is not numeric
    """
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValidationError(
            f"{field_name} must be numeric, got {type(value).__name__}",
            details={
                'field': field_name,
                'type': type(value).__name__,
                'value': str(value)[:100]
            }
        )
    return value


def ensure_positive(value: Union[int, float], field_name: str = "value") -> Union[int, float]:
    """
    Ensure a value is positive.

    Args:
        value: Value to check
        field_name: Name of field (for error message)

    Returns:
        Positive value

    Raises:
        ValidationError: If value is not positive
    """
    value = ensure_numeric(value, field_name)
    if value <= 0:
        raise ValidationError(
            f"{field_name} must be positive, got {value}",
            details={'field': field_name, 'value': value}
        )
    return value


def ensure_in_range(
    value: Union[int, float],
    min_val: Union[int, float] = 0,
    max_val: Union[int, float] = 100,
    field_name: str = "value"
) -> Union[int, float]:
    """
    Ensure a value is within range.

    Args:
        value: Value to check
        min_val: Minimum acceptable value
        max_val: Maximum acceptable value
        field_name: Name of field (for error message)

    Returns:
        Value in range

    Raises:
        ValidationError: If value outside range
    """
    value = ensure_numeric(value, field_name)
    if value < min_val or value > max_val:
        raise ValidationError(
            f"{field_name} must be between {min_val} and {max_val}, got {value}",
            details={
                'field': field_name,
                'value': value,
                'min': min_val,
                'max': max_val
            }
        )
    return value
