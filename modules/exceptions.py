"""
W-V38: Custom Exception Classes & Error Handling Framework

Provides structured exception hierarchy for better error handling
and debugging across the AI Stock Analyst system.
"""


class AIStockAnalystException(Exception):
    """Base exception for all AI Stock Analyst errors."""

    def __init__(self, message: str, code: str = None, details: dict = None):
        self.message = message
        self.code = code or self.__class__.__name__
        self.details = details or {}
        super().__init__(self.message)

    def to_dict(self):
        """Convert exception to dictionary for API responses."""
        return {
            'error': self.code,
            'message': self.message,
            'details': self.details
        }


# Data & Input Validation Errors
class ValidationError(AIStockAnalystException):
    """Raised when input validation fails."""
    pass


class DataQualityError(AIStockAnalystException):
    """Raised when data quality checks fail."""
    pass


class IncompleteDataError(DataQualityError):
    """Raised when required data is missing."""
    pass


# Scoring & Analysis Errors
class ScoringError(AIStockAnalystException):
    """Raised when score calculation fails."""
    pass


class RecommendationError(AIStockAnalystException):
    """Raised when recommendation generation fails."""
    pass


class RiskAnalysisError(AIStockAnalystException):
    """Raised when risk analysis fails."""
    pass


class FundamentalAnalysisError(AIStockAnalystException):
    """Raised when fundamental analysis fails."""
    pass


class TechnicalAnalysisError(AIStockAnalystException):
    """Raised when technical analysis fails."""
    pass


# Data Fetching Errors
class DataFetchError(AIStockAnalystException):
    """Raised when data fetching fails."""
    pass


class StockDataNotFoundError(DataFetchError):
    """Raised when stock data cannot be found."""
    pass


class MarketDataError(DataFetchError):
    """Raised when market data cannot be retrieved."""
    pass


# Portfolio & Transaction Errors
class PortfolioError(AIStockAnalystException):
    """Raised when portfolio operations fail."""
    pass


class TransactionError(AIStockAnalystException):
    """Raised when transaction processing fails."""
    pass


class InsufficientDataError(PortfolioError):
    """Raised when insufficient data for portfolio analysis."""
    pass


# Authentication & Authorization Errors
class AuthenticationError(AIStockAnalystException):
    """Raised when authentication fails."""
    pass


class AuthorizationError(AIStockAnalystException):
    """Raised when user lacks required permissions."""
    pass


# Database Errors
class DatabaseError(AIStockAnalystException):
    """Raised when database operations fail."""
    pass


class DatabaseConnectionError(DatabaseError):
    """Raised when database connection fails."""
    pass


# API & Integration Errors
class APIError(AIStockAnalystException):
    """Raised when API calls fail."""
    pass


class RateLimitError(APIError):
    """Raised when rate limit is exceeded."""
    pass


class TimeoutError(APIError):
    """Raised when API call times out."""
    pass


# Configuration Errors
class ConfigurationError(AIStockAnalystException):
    """Raised when configuration is invalid."""
    pass


class MissingConfigurationError(ConfigurationError):
    """Raised when required configuration is missing."""
    pass
