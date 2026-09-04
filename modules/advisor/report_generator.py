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


import textwrap
import io


def _build_report_pages(report_json: Dict[str, Any]) -> list:
    """
    Constructs multi-page structured text representation of the portfolio report.
    """
    pages = []

    # Page 1: Executive Summary, Return Metrics, Allocations
    p1 = [
        "=" * 70,
        "                    AI PORTFOLIO ADVISOR REPORT",
        "=" * 70,
        f"Report ID : {report_json.get('report_id', '-')}",
        f"Generated : {report_json.get('generated_at', '-')}",
        f"User ID   : {report_json.get('user_id', '-')}",
    ]
    if report_json.get("account_id"):
        p1.append(f"Account ID: {report_json.get('account_id')}")
    p1.extend([
        "-" * 70,
        "",
        "1. EXECUTIVE SUMMARY",
        "-" * 40,
    ])
    exec_summary = report_json.get("executive_summary", {})
    tot_val = float(exec_summary.get("total_portfolio_value", 0.0))
    cash_val = float(exec_summary.get("total_cash_balance", 0.0))
    cash_pct = float(exec_summary.get("cash_ratio_pct", 0.0))
    h_count = exec_summary.get("holdings_count", 0)
    tot_ret_pct = float(exec_summary.get("total_return_pct", 0.0))
    tot_ret_amt = float(exec_summary.get("total_return_amount", 0.0))

    p1.append(f"Total Portfolio Value : Rp {tot_val:,.2f}")
    p1.append(f"Total Cash Balance    : Rp {cash_val:,.2f} ({cash_pct:.1f}%)")
    p1.append(f"Total Holdings        : {h_count} position(s)")
    p1.append(f"Total Return          : {tot_ret_pct:.2f}% (Rp {tot_ret_amt:,.2f})")

    ret_metrics = report_json.get("return_metrics", {})
    twr = float(ret_metrics.get("twr_pct", 0.0))
    xirr = float(ret_metrics.get("xirr_pct", 0.0))
    p1.append(f"Time-Weighted (TWR)   : {twr:.2f}%")
    p1.append(f"Money-Weighted (XIRR) : {xirr:.2f}%")
    p1.append("")

    p1.append("2. ASSET ALLOCATION")
    p1.append("-" * 40)
    alloc = report_json.get("asset_allocation", {})
    if alloc:
        for acls, pct in alloc.items():
            p1.append(f"  * {acls:<18} : {pct:>6.2f}%")
    else:
        p1.append("  No asset allocation recorded.")
    p1.append("")

    p1.append("3. SECTOR ALLOCATION (EQUITIES)")
    p1.append("-" * 40)
    sectors = report_json.get("sector_allocation", {})
    if sectors:
        for sec, pct in sectors.items():
            p1.append(f"  * {sec:<20} : {pct:>6.2f}%")
    else:
        p1.append("  No equity sector data recorded.")
    p1.append("")

    intel = report_json.get("track_a_intelligence", {})
    if intel:
        p1.append("4. INTELLIGENCE & TRACK A METRICS")
        p1.append("-" * 40)
        fv_up = float(intel.get("weighted_fair_value_upside_pct", 0.0))
        ts = float(intel.get("weighted_technical_score", 0.0))
        p1.append(f"  Weighted Fair Value Upside : {fv_up:+.2f}%")
        p1.append(f"  Weighted Technical Score   : {ts:.1f} / 100")
        reg_dist = intel.get("regime_distribution", {})
        if reg_dist:
            dist_str = ", ".join(f"{k}: {v}" for k, v in reg_dist.items() if v > 0)
            if dist_str:
                p1.append(f"  Market Regime Distribution : {dist_str}")

    pages.append(p1)

    # Page 2: Recommendations, Risk Alerts & Disclaimers
    p2 = [
        "=" * 70,
        "              AI ADVISOR RECOMMENDATIONS & RISK ALERTS",
        "=" * 70,
        "",
        "5. AI RECOMMENDATIONS",
        "-" * 40,
    ]
    recs = report_json.get("ai_recommendations", {})
    buys = recs.get("top_buy", [])
    if buys:
        p2.append("[BUY RECOMMENDATIONS]")
        for b in buys:
            sym = b.get("symbol", "-")
            conf = float(b.get("confidence_score", 0.0))
            up = float(b.get("fair_value_upside_pct", 0.0))
            rat = b.get("rationale", "")
            p2.append(f"  * {sym} (Fair Value Upside: {up:+.2f}%, Confidence: {conf:.0f}%)")
            for sub in textwrap.wrap(f"Rationale: {rat}", width=64):
                p2.append(f"    {sub}")
    else:
        p2.append("[BUY RECOMMENDATIONS]: None at this time.")
    p2.append("")

    holds = recs.get("top_hold", [])
    if holds:
        p2.append("[HOLD RECOMMENDATIONS]")
        for h in holds:
            sym = h.get("symbol", "-")
            conf = float(h.get("confidence_score", 0.0))
            rat = h.get("rationale", "")
            p2.append(f"  * {sym} (Confidence: {conf:.0f}%)")
            for sub in textwrap.wrap(f"Rationale: {rat}", width=64):
                p2.append(f"    {sub}")
    p2.append("")

    sells = recs.get("top_sell_trim", [])
    if sells:
        p2.append("[SELL / TRIM RECOMMENDATIONS]")
        for s in sells:
            sym = s.get("symbol", "-")
            act = s.get("action", "SELL")
            conf = float(s.get("confidence_score", 0.0))
            rat = s.get("rationale", "")
            p2.append(f"  * {sym} [{act}] (Confidence: {conf:.0f}%)")
            for sub in textwrap.wrap(f"Rationale: {rat}", width=64):
                p2.append(f"    {sub}")
    p2.append("")

    p2.append("6. RISK ALERTS & ENGINE METRICS")
    p2.append("-" * 40)
    risk_eng = report_json.get("risk_engine", {})
    if risk_eng:
        var_pct = risk_eng.get("var_95_daily_pct")
        if var_pct is not None:
            p2.append(f"  Daily 95% Value at Risk (VaR): {float(var_pct):.2f}%")
        es_pct = risk_eng.get("es_95_pct")
        if es_pct is not None:
            p2.append(f"  Daily 95% Expected Shortfall : {float(es_pct):.2f}%")

    alerts = report_json.get("risk_alerts", [])
    if alerts:
        for a in alerts:
            sev = a.get("severity", "INFO")
            msg = a.get("message", "")
            for sub in textwrap.wrap(f"[{sev}] {msg}", width=66):
                p2.append(f"  {sub}")
    else:
        p2.append("  No critical risk alerts identified.")
    p2.append("")

    p2.extend([
        "-" * 70,
        "DISCLAIMER: This report is generated by AI Portfolio Advisor for informational",
        "purposes only and does not constitute financial advice or trade endorsement.",
        "-" * 70,
    ])
    pages.append(p2)
    return pages


def _generate_pdf_binary(pages_lines: list) -> bytes:
    """
    Generates a standards-compliant multi-page PDF document with accurate xref table.
    """
    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")

    num_pages = len(pages_lines)
    font_obj_id = 3 + 2 * num_pages
    page_obj_ids = [3 + 2 * i for i in range(num_pages)]
    content_obj_ids = [4 + 2 * i for i in range(num_pages)]

    offsets = {}

    def write_obj(obj_id: int, content_bytes: bytes):
        offsets[obj_id] = buf.tell()
        buf.write(f"{obj_id} 0 obj\n".encode("ascii"))
        buf.write(content_bytes)
        buf.write(b"\nendobj\n")

    # 1: Catalog
    write_obj(1, b"<< /Type /Catalog /Pages 2 0 R >>")

    # 2: Pages
    kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
    write_obj(2, f"<< /Type /Pages /Kids [{kids_str}] /Count {num_pages} >>".encode("ascii"))

    # Pages and Contents
    for i, lines in enumerate(pages_lines):
        page_id = page_obj_ids[i]
        content_id = content_obj_ids[i]

        stream_parts = ["BT\n/F1 10 Tf\n45 745 Td\n14 TL\n"]
        for line in lines:
            safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            stream_parts.append(f"({safe}) '\n")
        stream_parts.append("ET\n")
        stream_bytes = "".join(stream_parts).encode("latin-1", "replace")

        page_dict = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 {font_obj_id} 0 R >> >> "
            f"/Contents {content_id} 0 R >>"
        ).encode("ascii")
        write_obj(page_id, page_dict)

        content_obj_bytes = (
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream"
        )
        write_obj(content_id, content_obj_bytes)

    # Font object
    write_obj(font_obj_id, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    total_objects = font_obj_id
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {total_objects + 1}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for oid in range(1, total_objects + 1):
        pos = offsets[oid]
        buf.write(f"{pos:010d} 00000 n \n".encode("ascii"))

    buf.write(
        f"trailer\n<< /Size {total_objects + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF".encode("ascii")
    )

    return buf.getvalue()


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

    pages = _build_report_pages(report_json)
    pdf_bytes = _generate_pdf_binary(pages)

    with open(output_path, "wb") as f:
        f.write(pdf_bytes)

    logger.info(f"Portfolio report PDF successfully generated at {output_path} with {len(pages)} pages")
    return output_path
