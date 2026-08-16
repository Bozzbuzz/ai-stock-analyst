"""
CSV Transaction Importer (Task W11-2)
Provides Preview-Before-Commit pipeline with flexible column mapping.
Directs all commit executions through the core Transaction Engine.
File: data/ingestion/csv/importer.py
"""

import os
import csv
import io
import logging
from typing import Dict, Any, List, Optional, Union
from data.ingestion.csv.templates import get_broker_profile, BROKER_PROFILES
from modules.portfolio_core.asset import get_or_create_asset
from modules.transactions.engine import process_transaction

logger = logging.getLogger("data.ingestion.csv.importer")


def _clean_number(val: Any) -> float:
    """Helper to sanitize number strings with currency symbols, commas, or dots."""
    if val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace("Rp", "").replace("IDR", "").replace("$", "").replace(" ", "")
    # Handle European/Indonesian format (1.000,50) vs US format (1,000.50)
    if "." in s and "," in s:
        if s.find(".") < s.find(","):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s and "." not in s:
        # Check if comma is decimal or thousand separator
        parts = s.split(",")
        if len(parts) == 2 and len(parts[1]) <= 2:
            s = s.replace(",", ".")
        else:
            s = s.replace(",", "")
    try:
        return float(s) if s else 0.0
    except ValueError:
        return 0.0


def parse_csv_for_preview(
    csv_source: Union[str, bytes],
    profile_name: str = "GENERIC",
    custom_mapping: Optional[Dict[str, str]] = None
) -> Dict[str, Any]:
    """
    Parses CSV content and returns structured preview with validation feedback.
    Does NOT modify the database.
    """
    if isinstance(csv_source, bytes):
        text_data = csv_source.decode("utf-8-sig", errors="replace")
    elif os.path.exists(csv_source):
        with open(csv_source, "r", encoding="utf-8-sig", errors="replace") as f:
            text_data = f.read()
    else:
        text_data = str(csv_source)

    profile = get_broker_profile(profile_name)
    mapping = {**profile, **(custom_mapping or {})}
    type_map = mapping.get("type_map", profile.get("type_map", {}))

    # Detect delimiter
    sample = text_data[:2048]
    delimiter = ";" if sample.count(";") > sample.count(",") else ","

    reader = csv.DictReader(io.StringIO(text_data), delimiter=delimiter)
    
    parsed_rows = []
    valid_count = 0
    invalid_count = 0

    for idx, row in enumerate(reader, start=1):
        errors = []
        
        # 1. Map columns
        raw_date = row.get(mapping.get("date_col", "date"), "").strip()
        raw_type = row.get(mapping.get("type_col", "type"), "").strip().upper()
        raw_symbol = row.get(mapping.get("symbol_col", "symbol"), "").strip().upper()
        raw_qty = row.get(mapping.get("quantity_col", "quantity"), "0")
        raw_price = row.get(mapping.get("price_col", "price"), "0")
        raw_amount = row.get(mapping.get("amount_col", "amount"), "0")
        raw_fee = row.get(mapping.get("fee_col", "fee"), "0")
        raw_tax = row.get(mapping.get("tax_col", "tax"), "0")
        raw_notes = row.get(mapping.get("notes_col", "notes"), "")

        # 2. Normalize transaction type
        norm_type = type_map.get(raw_type, raw_type)
        if not norm_type:
            errors.append(f"Missing or unrecognized transaction type '{raw_type}'")

        # 3. Numeric sanitation
        quantity = _clean_number(raw_qty)
        price = _clean_number(raw_price)
        amount = _clean_number(raw_amount)
        fee = _clean_number(raw_fee)
        tax = _clean_number(raw_tax)

        if amount == 0.0 and quantity > 0 and price > 0:
            amount = quantity * price

        # 4. Symbol formatting (append .JK for IDX equities if missing)
        clean_symbol = raw_symbol
        if clean_symbol and not clean_symbol.endswith(".JK") and "-" not in clean_symbol and len(clean_symbol) == 4:
            clean_symbol = f"{clean_symbol}.JK"

        # 5. Validation rules
        if norm_type in ("BUY", "SELL"):
            if not clean_symbol:
                errors.append("Symbol is required for BUY/SELL")
            if quantity <= 0:
                errors.append("Quantity must be greater than 0")
            if price <= 0 and amount <= 0:
                errors.append("Price or Amount must be greater than 0")

        elif norm_type in ("DEPOSIT", "WITHDRAWAL", "DIVIDEND", "INTEREST", "COUPON"):
            if amount <= 0 and (quantity * price) <= 0:
                errors.append("Amount must be greater than 0")

        is_valid = len(errors) == 0
        if is_valid:
            valid_count += 1
        else:
            invalid_count += 1

        parsed_tx = {
            "transaction_type": norm_type,
            "symbol": clean_symbol if clean_symbol else None,
            "quantity": quantity,
            "price": price,
            "amount": amount,
            "fee": fee,
            "tax": tax,
            "transaction_date": raw_date if raw_date else None,
            "notes": raw_notes if raw_notes else f"Imported via CSV ({profile_name})"
        }

        parsed_rows.append({
            "row_index": idx,
            "raw_row": dict(row),
            "parsed_tx": parsed_tx,
            "is_valid": is_valid,
            "errors": errors
        })

    return {
        "status": "SUCCESS",
        "profile_used": profile_name,
        "total_rows": len(parsed_rows),
        "valid_rows_count": valid_count,
        "invalid_rows_count": invalid_count,
        "rows": parsed_rows
    }


def commit_csv_transactions(
    account_id: int,
    preview_data: Dict[str, Any],
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Executes approved transactions from a CSV preview through the central Transaction Engine.
    Guarantees asset resolution and atomic execution tracking.
    """
    rows = preview_data.get("rows", [])
    results = []
    success_count = 0
    failure_count = 0

    for item in rows:
        if not item.get("is_valid"):
            results.append({
                "row_index": item.get("row_index"),
                "status": "SKIPPED",
                "errors": item.get("errors", ["Invalid row"])
            })
            failure_count += 1
            continue

        tx_payload = item["parsed_tx"].copy()
        tx_payload["account_id"] = account_id

        # Resolve asset_id if symbol is present
        symbol = tx_payload.pop("symbol", None)
        if symbol:
            asset = get_or_create_asset(symbol, asset_class="EQUITY", db_path=db_path)
            tx_payload["asset_id"] = asset["id"]

        try:
            res = process_transaction(tx_payload, db_path=db_path)
            results.append({
                "row_index": item.get("row_index"),
                "status": "SUCCESS",
                "transaction_id": res["transaction"]["id"] if "transaction" in res else None
            })
            success_count += 1
        except Exception as e:
            logger.error(f"Error processing CSV row {item.get('row_index')}: {e}")
            results.append({
                "row_index": item.get("row_index"),
                "status": "FAILED",
                "errors": [str(e)]
            })
            failure_count += 1

    return {
        "status": "COMPLETED",
        "total_processed": len(rows),
        "successful": success_count,
        "failed": failure_count,
        "results": results
    }
