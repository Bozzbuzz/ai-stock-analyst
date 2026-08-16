"""
PDF Statement Parser & Extraction Engine (Task W11-4)
Extracts trades and corporate actions from text-based broker statement PDFs.
Assigns confidence ratings, flags ambiguous rows, and enforces mandatory manual review before commit.
File: data/ingestion/pdf/parser.py
"""

import io
import re
import logging
from typing import Dict, Any, List, Optional, Union
from pypdf import PdfReader
from modules.portfolio_core.asset import get_or_create_asset
from modules.transactions.engine import process_transaction

logger = logging.getLogger("data.ingestion.pdf.parser")

# Regex pattern for typical Indonesian trade confirmation lines:
# Examples:
# 2026-08-10 BUY BBCA.JK 100 9500 950000 1500
# 12/08/2026 BELI BBRI 500 4200 2100000 3150
# 15-08-2026 JUAL BMRI.JK 200 4500 900000
TRADE_LINE_PATTERN = re.compile(
    r"(?P<date>\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4})\s+"
    r"(?P<side>BUY|SELL|BELI|JUAL|DIVIDEND|DEPOSIT|WITHDRAWAL)\s+"
    r"(?P<symbol>[A-Z0-9]{4}(?:\.JK)?)\s+"
    r"(?P<qty>[\d,.]+)\s+"
    r"(?P<price>[\d,.]+)"
    r"(?:\s+(?P<amount>[\d,.]+))?"
    r"(?:\s+(?P<fee>[\d,.]+))?",
    re.IGNORECASE
)


def _clean_num(val: Optional[str]) -> float:
    if not val:
        return 0.0
    s = val.replace("Rp", "").replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        return 0.0


def extract_text_from_pdf(pdf_source: Union[str, bytes, io.BytesIO]) -> str:
    """Extracts raw text streams across all pages of a PDF file."""
    if isinstance(pdf_source, bytes):
        reader = PdfReader(io.BytesIO(pdf_source))
    elif isinstance(pdf_source, io.BytesIO):
        reader = PdfReader(pdf_source)
    else:
        reader = PdfReader(pdf_source)

    text_pages = []
    for page in reader.pages:
        extracted = page.extract_text()
        if extracted:
            text_pages.append(extracted)
    return "\n".join(text_pages)


def parse_pdf_statement_for_preview(
    pdf_source: Union[str, bytes, io.BytesIO],
    institution_hint: Optional[str] = None
) -> Dict[str, Any]:
    """
    Parses a PDF statement for preview.
    Extracts candidates, scores confidence, flags ambiguous lines, and requires user review.
    """
    full_text = extract_text_from_pdf(pdf_source)
    lines = [l.strip() for l in full_text.splitlines() if l.strip()]

    candidates = []
    high_conf_count = 0
    low_conf_count = 0

    for idx, line in enumerate(lines, start=1):
        match = TRADE_LINE_PATTERN.search(line)
        if match:
            gd = match.groupdict()
            side_raw = gd["side"].upper()
            side = "BUY" if side_raw in ("BUY", "BELI") else "SELL" if side_raw in ("SELL", "JUAL") else side_raw
            
            raw_sym = gd["symbol"].upper()
            symbol = f"{raw_sym}.JK" if not raw_sym.endswith(".JK") and len(raw_sym) == 4 else raw_sym
            
            qty = _clean_num(gd.get("qty"))
            price = _clean_num(gd.get("price"))
            amount = _clean_num(gd.get("amount"))
            fee = _clean_num(gd.get("fee"))

            if amount == 0.0 and qty > 0 and price > 0:
                amount = qty * price

            # Confidence scoring
            confidence = 0.50
            if qty > 0 and price > 0:
                confidence += 0.30
            if abs(amount - (qty * price)) < 1.0 or amount == (qty * price):
                confidence += 0.15
            if fee > 0:
                confidence += 0.05

            is_ambiguous = confidence < 0.85
            if not is_ambiguous:
                high_conf_count += 1
            else:
                low_conf_count += 1

            candidates.append({
                "line_index": idx,
                "raw_text": line,
                "confidence": round(confidence, 2),
                "is_ambiguous": is_ambiguous,
                "parsed_tx": {
                    "transaction_type": side,
                    "symbol": symbol,
                    "quantity": qty,
                    "price": price,
                    "amount": amount,
                    "fee": fee,
                    "tax": 0.0,
                    "transaction_date": gd["date"],
                    "notes": f"Extracted from PDF Statement ({institution_hint or 'Broker'})"
                }
            })

    return {
        "status": "SUCCESS",
        "total_lines_scanned": len(lines),
        "candidates_found": len(candidates),
        "high_confidence_count": high_conf_count,
        "low_confidence_count": low_conf_count,
        "manual_review_required": True,
        "candidates": candidates
    }


def commit_pdf_transactions(
    account_id: int,
    approved_candidates: List[Dict[str, Any]],
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Commits user-approved transaction rows extracted from PDF statements.
    Executes through the standard Transaction Engine.
    """
    results = []
    success = 0
    failed = 0

    for item in approved_candidates:
        tx_data = item.get("parsed_tx", item).copy()
        tx_data["account_id"] = account_id

        symbol = tx_data.pop("symbol", None)
        if symbol:
            asset = get_or_create_asset(symbol, asset_class="EQUITY", db_path=db_path)
            tx_data["asset_id"] = asset["id"]

        try:
            res = process_transaction(tx_data, db_path=db_path)
            results.append({
                "status": "SUCCESS",
                "transaction_id": res["transaction"]["id"] if "transaction" in res else None
            })
            success += 1
        except Exception as e:
            logger.error(f"Error committing PDF transaction: {e}")
            results.append({
                "status": "FAILED",
                "errors": [str(e)]
            })
            failed += 1

    return {
        "status": "COMPLETED",
        "total_processed": len(approved_candidates),
        "successful": success,
        "failed": failed,
        "results": results
    }
