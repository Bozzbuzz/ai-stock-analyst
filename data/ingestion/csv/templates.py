"""
CSV Broker Mapping Templates (Task W11-2)
Pre-configured column profiles for major Indonesian brokers and crypto exchanges.
Extensible without modifying the core parsing engine.
File: data/ingestion/csv/templates.py
"""

from typing import Dict, Any

BROKER_PROFILES: Dict[str, Dict[str, Any]] = {
    "GENERIC": {
        "date_col": "date",
        "type_col": "type",
        "symbol_col": "symbol",
        "quantity_col": "quantity",
        "price_col": "price",
        "amount_col": "amount",
        "fee_col": "fee",
        "tax_col": "tax",
        "notes_col": "notes",
        "type_map": {
            "BUY": "BUY",
            "BELI": "BUY",
            "SELL": "SELL",
            "JUAL": "SELL",
            "DIVIDEND": "DIVIDEND",
            "DEPOSIT": "DEPOSIT",
            "WITHDRAWAL": "WITHDRAWAL",
            "INTEREST": "INTEREST",
            "FEE": "FEE",
            "TAX": "TAX",
            "SPLIT": "SPLIT",
            "BONUS": "BONUS"
        }
    },
    "MANDIRI_SEKURITAS": {
        "date_col": "Trade Date",
        "type_col": "B/S",
        "symbol_col": "Stock Code",
        "quantity_col": "Shares",
        "price_col": "Price",
        "amount_col": "Gross Amount",
        "fee_col": "Broker Fee",
        "tax_col": "VAT",
        "notes_col": "Remarks",
        "type_map": {
            "B": "BUY",
            "BUY": "BUY",
            "S": "SELL",
            "SELL": "SELL",
            "DIV": "DIVIDEND",
            "DIVIDEND": "DIVIDEND"
        }
    },
    "IPOT": {
        "date_col": "Date",
        "type_col": "Transaction Type",
        "symbol_col": "Code",
        "quantity_col": "Volume (Shares)",
        "price_col": "Price",
        "amount_col": "Val (Gross)",
        "fee_col": "Fee",
        "tax_col": "Tax",
        "notes_col": "Notes",
        "type_map": {
            "BUY": "BUY",
            "BELI": "BUY",
            "SELL": "SELL",
            "JUAL": "SELL",
            "DIVIDEND": "DIVIDEND",
            "CASH IN": "DEPOSIT",
            "CASH OUT": "WITHDRAWAL"
        }
    },
    "STOCKBIT": {
        "date_col": "Transaction Date",
        "type_col": "Type",
        "symbol_col": "Ticker",
        "quantity_col": "Shares",
        "price_col": "Average Price",
        "amount_col": "Total Value",
        "fee_col": "Fees",
        "tax_col": "Levy & Tax",
        "notes_col": "Order ID",
        "type_map": {
            "BUY": "BUY",
            "SELL": "SELL",
            "DIVIDEND": "DIVIDEND",
            "DEPOSIT": "DEPOSIT",
            "WITHDRAWAL": "WITHDRAWAL"
        }
    },
    "BINANCE": {
        "date_col": "Date(UTC)",
        "type_col": "Side",
        "symbol_col": "Pair",
        "quantity_col": "Executed",
        "price_col": "Price",
        "amount_col": "Amount",
        "fee_col": "Fee",
        "tax_col": "Tax",
        "notes_col": "OrderNo",
        "type_map": {
            "BUY": "BUY",
            "SELL": "SELL",
            "DEPOSIT": "DEPOSIT",
            "WITHDRAW": "WITHDRAWAL"
        }
    }
}


def get_broker_profile(name: str) -> Dict[str, Any]:
    """Retrieves broker mapping profile by name or defaults to GENERIC."""
    norm_name = name.upper().strip().replace(" ", "_")
    return BROKER_PROFILES.get(norm_name, BROKER_PROFILES["GENERIC"])
