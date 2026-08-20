"""
Portfolio Advisor Conversational Agent (Task W11.5-5)
Interactive financial AI agent answering natural language queries grounded in user portfolio data,
Track A convergence metrics, and multi-asset intelligence.
File: modules/agents/portfolio_advisor_agent.py
"""

import json
import logging
from typing import Dict, Any, Optional
from modules.agents.base_agent import BaseAgent, get_user_rate_limit_info
from modules.advisor.portfolio_analyzer import analyze_user_portfolio
from modules.advisor.recommendation_engine import generate_portfolio_recommendations
from modules.performance.income_calendar import get_user_income_calendar
from modules.performance.tax_summary import get_annual_tax_cost_breakdown, DISCLAIMER_TEXT

logger = logging.getLogger("modules.agents.portfolio_advisor_agent")

SYSTEM_ADVISOR_INSTRUCTION = """
You are Antigravity Portfolio Advisor, an elite institutional-grade investment strategist.
Your responsibility is to provide precise, data-driven, and objective financial guidance to users.

Guidelines:
1. Always ground your analysis strictly on the provided portfolio snapshot, holdings, Fair Value, Market Regime, dividend projections, and tax summary data.
2. Never invent or hallucinate stock prices, yields, or balances not present in the context.
3. Be concise, actionable, and transparent about risk vs reward.
4. If asked for recommendations, reference the BUY, HOLD, or SELL categories with their respective rationales.
5. Communicate in clear, professional Indonesian (or English if prompted in English).
6. Always preserve tax and dividend estimation disclaimers when discussing tax or dividend projections.
"""


class PortfolioAdvisorAgent(BaseAgent):
    """
    Conversational portfolio advisor agent with conversational memory and contextual grounding.
    """

    def __init__(self, provider: Optional[str] = None):
        super().__init__(agent_name="AntigravityAdvisor", provider=provider)

    def answer_user_query(
        self,
        user_id: int,
        query_text: str,
        account_id: Optional[int] = None,
        db_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Processes user financial questions with live portfolio context injection and session memory.
        """
        # 1. Fetch live anonymized portfolio, recommendation, dividend, and tax context
        analysis = analyze_user_portfolio(user_id, account_id=account_id, db_path=db_path)
        recommendations = generate_portfolio_recommendations(user_id, account_id=account_id, db_path=db_path)
        
        income_cal = {}
        try:
            income_cal = get_user_income_calendar(user_id, db_path=db_path)
        except Exception as e:
            logger.warning(f"Error getting income calendar for advisor query: {e}")

        tax_sum = {}
        try:
            tax_sum = get_annual_tax_cost_breakdown(user_id, db_path=db_path)
        except Exception as e:
            logger.warning(f"Error getting tax summary for advisor query: {e}")

        macro_ctx = {}
        try:
            from modules.macro.indonesia_macro import get_indonesia_macro_context
            macro_ctx = get_indonesia_macro_context(db_path=db_path)
        except Exception as e:
            logger.warning(f"Error getting macro context for advisor query: {e}")

        context_payload = {
            "total_portfolio_value": analysis.get("total_portfolio_value", 0.0),
            "total_cash": analysis.get("total_cash_balance", 0.0),
            "cash_ratio_pct": analysis.get("cash_ratio_pct", 0.0),
            "return_metrics": analysis.get("return_metrics", {}),
            "macro_context": macro_ctx.get("indicators", {}),
            "asset_allocation": analysis.get("asset_allocation", {}),
            "sector_allocation": analysis.get("sector_allocation", {}),
            "concentration_risk": analysis.get("concentration_risk", {}),
            "risk_alerts": analysis.get("risk_alerts", []),
            "risk_engine": analysis.get("risk_engine", {}),
            "dividend_income_summary": {
                "total_projected_annual": income_cal.get("total_projected_annual", 0.0),
                "events_count": len(income_cal.get("events", [])),
                "disclaimer": "Estimasi/proyeksi pendapatan dividen dan kupon."
            },
            "annual_tax_summary": {
                "tax_year": tax_sum.get("tax_year"),
                "total_tax_paid": tax_sum.get("total_tax_paid", 0.0),
                "total_broker_fee": tax_sum.get("total_broker_fee", 0.0),
                "disclaimer": tax_sum.get("disclaimer", DISCLAIMER_TEXT)
            },
            "top_holdings": [
                {
                    "symbol": h.get("symbol"),
                    "asset_class": h.get("asset_class"),
                    "weight_pct": h.get("weight_pct"),
                    "unrealized_pnl": h.get("unrealized_pnl"),
                    "fair_value": h.get("fair_value"),
                    "market_regime": h.get("market_regime")
                }
                for h in analysis.get("top_holdings", [])[:6]
            ],
            "recommendations": {
                "buy": recommendations.get("buy_recommendations", [])[:2],
                "hold": recommendations.get("hold_recommendations", [])[:2],
                "sell_trim": recommendations.get("sell_recommendations", [])[:2]
            }
        }

        # 2. Format grounded prompt
        prompt = (
            f"User Query: {query_text}\n\n"
            f"--- LIVE PORTFOLIO CONTEXT ---\n"
            f"{json.dumps(context_payload, indent=2)}\n\n"
            f"Please answer the user's question directly using the above portfolio context."
        )

        # 3. Add to agent memory
        self.add_to_memory(role="user", content=query_text)

        # 4. Dispatch to LLM
        response = self.think(
            prompt=prompt,
            system_instruction=SYSTEM_ADVISOR_INSTRUCTION,
            user_id=user_id
        )

        rate_limit_info = get_user_rate_limit_info(user_id)

        if response.get("status") == "SUCCESS":
            answer_text = response.get("data", {}).get("content") or response.get("data", {}).get("answer") or str(response.get("data"))
            self.add_to_memory(role="assistant", content=answer_text)
            return {
                "status": "SUCCESS",
                "user_id": user_id,
                "query": query_text,
                "answer": answer_text,
                "agent": self.agent_name,
                "provider": response.get("provider"),
                "memory_turns_count": len(self.memory_buffer),
                "rate_limit_info": rate_limit_info
            }
        else:
            if isinstance(response, dict):
                response["rate_limit_info"] = rate_limit_info
            return response

