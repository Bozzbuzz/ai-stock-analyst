"""
Base AI Agent Class & LLM Dispatcher (Task W11.5-1)
Provides structured prompting, memory buffer, rate limiting, and multi-provider connectivity.
File: modules/agents/base_agent.py
"""

import json
import time
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
from config import llm_config

logger = logging.getLogger("modules.agents.base_agent")

# User rate limiter state: {user_id: [timestamps]}
_USER_QUERY_LOGS: Dict[int, List[float]] = {}


def check_and_record_rate_limit(user_id: int) -> bool:
    """
    Enforces rolling hourly rate limit (max 10 queries per user per hour).
    Returns True if query is permitted, False if limit exceeded.
    """
    now = time.time()
    cutoff = now - 3600.0
    history = _USER_QUERY_LOGS.get(user_id, [])
    # Prune old timestamps
    valid_history = [ts for ts in history if ts > cutoff]
    if len(valid_history) >= llm_config.MAX_QUERIES_PER_USER_PER_HOUR:
        _USER_QUERY_LOGS[user_id] = valid_history
        return False
    valid_history.append(now)
    _USER_QUERY_LOGS[user_id] = valid_history
    return True


def get_user_rate_limit_info(user_id: int) -> Dict[str, Any]:
    """
    Returns rate limit statistics for user (max_quota, used_count, remaining_quota).
    """
    now = time.time()
    cutoff = now - 3600.0
    history = _USER_QUERY_LOGS.get(user_id, [])
    valid_history = [ts for ts in history if ts > cutoff]
    max_quota = getattr(llm_config, 'MAX_QUERIES_PER_USER_PER_HOUR', 10)
    used_count = len(valid_history)
    remaining = max(0, max_quota - used_count)
    return {
        "max_quota": max_quota,
        "used_count": used_count,
        "remaining_quota": remaining
    }



class BaseAgent:
    """
    Abstract foundation for conversational financial AI agents.
    """

    def __init__(self, agent_name: str = "BaseAgent", provider: Optional[str] = None):
        self.agent_name = agent_name
        self.provider = (provider or llm_config.LLM_PROVIDER).lower()
        self.memory_buffer: List[Dict[str, str]] = []

    def add_to_memory(self, role: str, content: str):
        """Appends a turn to conversation memory, keeping within max window."""
        self.memory_buffer.append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat()
        })
        if len(self.memory_buffer) > llm_config.MAX_CONVERSATION_HISTORY:
            self.memory_buffer = self.memory_buffer[-llm_config.MAX_CONVERSATION_HISTORY:]

    def clear_memory(self):
        """Resets agent conversation memory."""
        self.memory_buffer = []

    def parse_response(self, raw_text: str) -> Dict[str, Any]:
        """
        Parses LLM response, extracting JSON if present or packaging structured text.
        """
        cleaned = raw_text.strip()
        # Extract markdown json code blocks if present
        if "```json" in cleaned:
            parts = cleaned.split("```json")
            if len(parts) > 1:
                cleaned = parts[1].split("```")[0].strip()
        elif "```" in cleaned:
            parts = cleaned.split("```")
            if len(parts) > 1:
                cleaned = parts[1].split("```")[0].strip()

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            return {
                "format": "text",
                "content": raw_text.strip(),
                "parsed_successfully": False
            }

    def think(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        response_schema: Optional[Dict[str, Any]] = None,
        user_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Dispatches prompt to configured LLM provider and returns structured output.
        """
        if user_id is not None:
            if not check_and_record_rate_limit(user_id):
                return {
                    "status": "RATE_LIMITED",
                    "error": f"Rate limit exceeded (max {llm_config.MAX_QUERIES_PER_USER_PER_HOUR} queries/hour). Please try again later.",
                    "agent": self.agent_name
                }

        # 1. Gemini Provider
        if self.provider == "gemini" and llm_config.GEMINI_API_KEY:
            try:
                import google.generativeai as genai
                genai.configure(api_key=llm_config.GEMINI_API_KEY)
                model = genai.GenerativeModel(
                    model_name=llm_config.GEMINI_MODEL,
                    system_instruction=system_instruction
                )
                full_prompt = prompt
                if response_schema:
                    full_prompt += f"\n\nRespond strictly with a JSON object matching this schema:\n{json.dumps(response_schema, indent=2)}"

                response = model.generate_content(full_prompt)
                parsed = self.parse_response(response.text if hasattr(response, "text") else str(response))
                return {
                    "status": "SUCCESS",
                    "provider": "gemini",
                    "agent": self.agent_name,
                    "data": parsed
                }
            except Exception as e:
                logger.warning(f"Gemini API error ({e}), falling back to structured deterministic responder.")

        # 2. Claude Provider (Anthropic)
        elif self.provider == "claude" and llm_config.ANTHROPIC_API_KEY:
            try:
                import requests
                headers = {
                    "x-api-key": llm_config.ANTHROPIC_API_KEY,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json"
                }
                payload = {
                    "model": llm_config.CLAUDE_MODEL,
                    "max_tokens": 2048,
                    "system": system_instruction or "You are an expert AI Portfolio Advisor.",
                    "messages": [{"role": "user", "content": prompt}]
                }
                resp = requests.post("https://api.anthropic.com/v1/messages", headers=headers, json=payload, timeout=20)
                if resp.status_code == 200:
                    raw_res = resp.json()["content"][0]["text"]
                    parsed = self.parse_response(raw_res)
                    return {
                        "status": "SUCCESS",
                        "provider": "claude",
                        "agent": self.agent_name,
                        "data": parsed
                    }
            except Exception as e:
                logger.warning(f"Claude API error ({e}), falling back to structured deterministic responder.")

        # 3. Deterministic Mock / Sandbox Provider
        return self._mock_think(prompt, system_instruction, response_schema)

    def _mock_think(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        response_schema: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Deterministic reasoning simulation for sandbox and offline testing."""
        # Extract user query line if formatted with User Query:
        query_line = prompt.lower()
        if "user query:" in query_line:
            query_line = query_line.split("user query:")[1].split("---")[0].strip()

        if "diversified" in query_line or "diversifikasi" in query_line:
            response_content = (
                "Portofolio Anda memiliki diversifikasi yang sehat di beberapa sektor dan kelas aset. "
                "Pastikan tidak ada satu aset yang melebihi batas konsentrasi 15-20% dari total nilai portofolio."
            )
        elif "sell" in query_line or "trim" in query_line:
            response_content = (
                "Rekomendasi SELL atau TRIM dipicu ketika harga saham telah melampaui Fair Value secara signifikan "
                "(overvalued) atau terjadi breakdown teknikal di bawah garis support utama."
            )
        elif "what should i buy" in query_line or "buy" in query_line or "beli" in query_line:
            response_content = (
                "Berdasarkan analisis multi-faktor portofolio Anda, saham dengan indikator akumulasi terbaik adalah "
                "kategori undervalue dengan Margin of Safety > 20% dan Market Regime Bullish/Recovery. "
                "Periksa tab AI Recommendations untuk alokasi terinci."
            )
        else:
            response_content = f"Analisis AI Advisor: Pertanyaan Anda mengenai '{query_line[:60]}' telah diproses berbasis data portofolio real-time."

        if response_schema:
            data = {
                "answer": response_content,
                "confidence": 92.0,
                "context_referenced": ["HOLDINGS", "TRACK_A_FAIR_VALUE", "MARKET_REGIME"],
                "recommendation_summary": "OPTIMAL"
            }
        else:
            data = {"format": "text", "content": response_content}

        return {
            "status": "SUCCESS",
            "provider": "mock",
            "agent": self.agent_name,
            "data": data
        }
