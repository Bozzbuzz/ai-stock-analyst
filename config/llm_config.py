"""
LLM Configuration Module (Task W11.5-1)
Manages multi-provider LLM settings (Google Gemini / Anthropic Claude / Mock) and rate limits.
File: config/llm_config.py
"""

import os
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

# Provider selection: 'gemini', 'claude', or 'mock'
LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "gemini").lower().strip()

# API Keys (loaded strictly from environment variables, never hardcoded)
GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY")
ANTHROPIC_API_KEY: Optional[str] = os.getenv("ANTHROPIC_API_KEY")

# Model configuration
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
CLAUDE_MODEL: str = os.getenv("CLAUDE_MODEL", "claude-3-5-sonnet-20241022")

# Operational parameters
MAX_QUERIES_PER_USER_PER_HOUR: int = int(os.getenv("MAX_QUERIES_PER_USER_PER_HOUR", "10"))
MAX_CONVERSATION_HISTORY: int = int(os.getenv("MAX_CONVERSATION_HISTORY", "20"))
ADVISOR_CACHE_TTL_SECONDS: int = int(os.getenv("ADVISOR_CACHE_TTL_SECONDS", "3600"))
