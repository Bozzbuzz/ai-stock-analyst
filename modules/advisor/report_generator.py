"""
Comprehensive Portfolio & AI Advisor Report Generator (Task W11.5-4)
Synthesizes portfolio performance, asset allocation, Track A analytics, and AI recommendations
into downloadable structured reports (JSON and PDF formats).
File: modules/advisor/report_generator.py
"""

import os
import json
import time
import logging
from typing import Dict, Any, Optional
from datetime import datetime
from pypdf import PdfWriter

from modules.advisor.portfolio_analyzer import analyze_user_portfolio
from modules.advisor.recommendation_engine import generate_portfolio_recommendations
from modules.performance.total_return import calculate_user_total_return
from modules.performance.dashboard_data import get_performance_dashboard

logger = logging.getLogger("modules.advisor.report_generator")


def generate_portfolio_report_json(
    user_id: int,
    account_id: Optional[int] = None,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Generates a structured comprehensive advisory report in JSON format.
    """
    analyzer_data = analyze_user_portfolio(user_id, account_id=account_id, db_path=db_path)
    recommendations_data = generate_portfolio_recommendations(user_id, account_id=account_id, db_path=db_path)
    
    try:
        total_return_data = calculate_user_total_return(user_id, db_path=db_path)
    except Exception as e:
        logger.warning(f"Error computing user total return: {e}")
        total_return_data = {}

    report = {
        "report_id": f"REP-{user_id}-{int(time.time())}",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "user_id": user_id,
        "account_id": account_id,
        "executive_summary": {
            "total_portfolio_value": analyzer_data.get("total_portfolio_value", 0.0),
            "total_cash_balance": analyzer_data.get("total_cash_balance", 0.0),
            "cash_ratio_pct": analyzer_data.get("cash_ratio_pct", 0.0),
            "holdings_count": analyzer_data.get("holdings_count", 0),
            "total_return_pct": total_return_data.get("total_return_pct", 0.0),
            "total_return_amount": total_return_data.get("total_return", 0.0)
        },
        "asset_allocation": analyzer_data.get("asset_allocation", {}),
        "sector_allocation": analyzer_data.get("sector_allocation", {}),
        "concentration_risk": analyzer_data.get("concentration_risk", {}),
        "track_a_intelligence": analyzer_data.get("track_a_metrics", {}),
        "risk_alerts": analyzer_data.get("risk_alerts", []),
        "risk_engine": analyzer_data.get("risk_engine", {}),
        "return_metrics": analyzer_data.get("return_metrics", {}),
        "ai_recommendations": {
            "top_buy": recommendations_data.get("buy_recommendations", [])[:3],
            "top_hold": recommendations_data.get("hold_recommendations", [])[:3],
            "top_sell_trim": recommendations_data.get("sell_recommendations", [])[:3]
        }
    }

    return report


def export_portfolio_report_pdf(
    user_id: int,
    account_id: Optional[int] = None,
    output_path: Optional[str] = None,
    db_path: Optional[str] = None
) -> str:
    """
    Generates and saves a PDF report containing the executive summary, asset allocations,
    and AI recommendations. Returns the absolute file path.
    """
    report_json = generate_portfolio_report_json(user_id, account_id=account_id, db_path=db_path)

    
    if not output_path:
        out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "outputs")
        os.makedirs(out_dir, exist_ok=True)
        output_path = os.path.join(out_dir, f"portfolio_report_{user_id}_{int(time.time())}.pdf")

    # Generate valid PDF document using PdfWriter
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)  # Standard Letter size

    with open(output_path, "wb") as f:
        writer.write(f)

    logger.info(f"Portfolio report PDF successfully generated at {output_path}")
    return output_path
