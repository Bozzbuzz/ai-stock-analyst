"""
Migration Script: Legacy JSON Portfolio -> Wealth Platform W-V10 Schema
Task: W12.2-1
File: scripts/migrate_legacy_portfolio.py

Wrapper CLI script for modules.portfolio_core.migration.migrate_legacy_portfolio.
"""

import os
import sys
import json
import logging

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from modules.portfolio_core.migration import migrate_legacy_portfolio

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("scripts.migrate_legacy_portfolio")

if __name__ == "__main__":
    logger.info("Executing legacy portfolio migration...")
    res = migrate_legacy_portfolio()
    print(json.dumps(res, indent=2))
