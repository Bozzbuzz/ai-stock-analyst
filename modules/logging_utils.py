"""
W-V40: Comprehensive Logging Infrastructure

Provides structured logging setup for the entire system with:
- Structured JSON logging
- Error tracking with context
- Audit trail for decisions
- Performance monitoring
"""

import logging
import logging.config
import json
import sys
from datetime import datetime
from functools import wraps
from typing import Any, Callable, Optional
import time


# Configure JSON logging
class JSONFormatter(logging.Formatter):
    """Format log records as JSON for structured logging."""

    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            'timestamp': datetime.utcnow().isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno,
        }

        # Add exception info if present
        if record.exc_info:
            log_data['exception'] = self.formatException(record.exc_info)

        # Add extra fields
        if hasattr(record, 'extra_fields'):
            log_data.update(record.extra_fields)

        return json.dumps(log_data)


def setup_logging(log_level: str = 'INFO', log_file: Optional[str] = None):
    """Setup logging configuration for the system."""

    # Create logger
    logger = logging.getLogger()
    logger.setLevel(getattr(logging, log_level))

    # Clear existing handlers
    logger.handlers.clear()

    # Console handler (JSON format)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(JSONFormatter())
    logger.addHandler(console_handler)

    # File handler (if specified)
    if log_file:
        try:
            file_handler = logging.FileHandler(log_file)
            file_handler.setFormatter(JSONFormatter())
            logger.addHandler(file_handler)
        except Exception as e:
            logger.warning(f"Failed to setup file logging: {e}")

    return logger


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance."""
    return logging.getLogger(name)


def log_with_context(
    logger: logging.Logger,
    level: str,
    message: str,
    **context
):
    """Log a message with additional context fields."""
    record = logging.makeLogRecord({
        'name': logger.name,
        'level': getattr(logging, level),
        'msg': message,
        'extra_fields': context
    })
    logger.handle(record)


def track_performance(logger: logging.Logger, operation: str):
    """Decorator to track operation performance."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            start_time = time.time()
            try:
                result = func(*args, **kwargs)
                duration = time.time() - start_time
                log_with_context(
                    logger,
                    'INFO',
                    f"{operation} completed successfully",
                    operation=operation,
                    duration_ms=round(duration * 1000, 2),
                    status='success'
                )
                return result
            except Exception as e:
                duration = time.time() - start_time
                log_with_context(
                    logger,
                    'ERROR',
                    f"{operation} failed: {str(e)}",
                    operation=operation,
                    duration_ms=round(duration * 1000, 2),
                    status='error',
                    error_type=type(e).__name__
                )
                raise
        return wrapper
    return decorator


def audit_log(
    logger: logging.Logger,
    action: str,
    user_id: Optional[str] = None,
    **details
):
    """Create an audit log entry for important decisions."""
    log_with_context(
        logger,
        'INFO',
        f"AUDIT: {action}",
        action=action,
        user_id=user_id,
        timestamp=datetime.utcnow().isoformat(),
        **details
    )


# Module-specific loggers
fundamental_logger = get_logger('fundamental')
technical_logger = get_logger('technical')
risk_logger = get_logger('risk')
scoring_logger = get_logger('scoring')
recommendation_logger = get_logger('recommendation')
portfolio_logger = get_logger('portfolio')
market_logger = get_logger('market')
auth_logger = get_logger('auth')
api_logger = get_logger('api')


# Initialize logging on module import
setup_logging()
