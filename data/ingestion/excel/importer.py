"""
Excel Transaction Importer (Task W11-3)
Extracts tabular trade statements from Excel spreadsheets (.xlsx, .xls) and routes through the preview & commit pipeline.
File: data/ingestion/excel/importer.py
"""

import io
import openpyxl
import logging
from typing import Dict, Any, List, Optional, Union
from data.ingestion.csv.importer import parse_csv_for_preview, commit_csv_transactions
from data.ingestion.csv.templates import get_broker_profile

logger = logging.getLogger("data.ingestion.excel.importer")


def parse_excel_for_preview(
    excel_source: Union[str, bytes, io.BytesIO],
    sheet_name: Optional[str] = None,
    profile_name: str = "GENERIC",
    custom_mapping: Optional[Dict[str, str]] = None
) -> Dict[str, Any]:
    """
    Extracts rows from an Excel workbook and converts them into CSV format for unified preview parsing.
    """
    if isinstance(excel_source, bytes):
        wb = openpyxl.load_workbook(io.BytesIO(excel_source), data_only=True)
    elif isinstance(excel_source, io.BytesIO):
        wb = openpyxl.load_workbook(excel_source, data_only=True)
    else:
        wb = openpyxl.load_workbook(excel_source, data_only=True)

    sheet = wb[sheet_name] if sheet_name and sheet_name in wb.sheetnames else wb.active

    # Extract rows as comma-separated string buffer
    output_buf = io.StringIO()
    for row in sheet.iter_rows(values_only=True):
        if not any(row):  # Skip completely empty rows
            continue
        # Convert row values to string, handling None and dates
        str_cells = []
        for cell in row:
            if cell is None:
                str_cells.append("")
            else:
                str_cells.append(str(cell).strip().replace(",", " "))
        output_buf.write(",".join(str_cells) + "\n")

    csv_text = output_buf.getvalue()
    wb.close()

    return parse_csv_for_preview(
        csv_text,
        profile_name=profile_name,
        custom_mapping=custom_mapping
    )


def commit_excel_transactions(
    account_id: int,
    preview_data: Dict[str, Any],
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Reuses the unified commit pipeline for Excel previews.
    """
    return commit_csv_transactions(account_id, preview_data, db_path=db_path)
