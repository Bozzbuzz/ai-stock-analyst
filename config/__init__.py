"""
Config package for AI Stock Analyst.
Re-exports root configuration parameters and LLM settings.
"""

import os

# Default watchlist tickers
DEFAULT_WATCHLIST = ["BBRI", "BMRI", "BBCA", "BBNI", "ASII", "TLKM", "GOTO"]

# Yahoo Finance Download settings
SCAN_PERIOD = "1y"
DOWNLOAD_TIMEOUT = 30

# Retry configuration
RETRY_COUNT = 3
BACKOFF_SECONDS = 2

# Cache configurations
CACHE_EXPIRY_HOURS = 24
CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cache")

# Dynamic workers settings
MAX_WORKERS = 16

# Watchlist file paths
WATCHLIST_TXT_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Watchlist", "watchlist.txt")
WATCHLIST_JSON_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "watchlist.json")

# Logging configuration
LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
LOG_FILE_PATH = os.path.join(LOG_DIR, "scanner.log")

# Output directory
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "outputs")
