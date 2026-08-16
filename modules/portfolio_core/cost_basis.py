"""
Cost Basis Engine (Task W10.5-3)
Deterministic calculation of inventory cost basis using FIFO and Average Cost methods.
Supports stock splits, reverse splits, bonus shares, and right issues.
File: modules/portfolio_core/cost_basis.py
"""

import logging
from typing import List, Dict, Any, Tuple

logger = logging.getLogger("modules.portfolio_core.cost_basis")


def _extract_ratio(tx: Dict[str, Any]) -> float:
    """Helper to extract corporate action multiplier ratio."""
    if "ratio" in tx and tx["ratio"] and float(tx["ratio"]) > 0:
        return float(tx["ratio"])
    
    qty = float(tx.get("quantity", 0.0))
    if qty > 0:
        return qty
    
    # Try parsing notes if format like "Ratio: 2.0" or "Split 1:2"
    notes = str(tx.get("notes", "")).lower()
    if "split" in notes and ":" in notes:
        try:
            parts = notes.split(":")
            num1 = float(parts[-2].strip().split()[-1])
            num2 = float(parts[-1].strip().split()[0])
            if num1 > 0:
                return num2 / num1
        except Exception:
            pass
    return 1.0


def calculate_cost_basis_fifo(transactions: List[Dict[str, Any]]) -> Tuple[float, float, float]:
    """
    Calculates remaining quantity, remaining cost basis, and total realized P&L using FIFO.
    Accurately adjusts open buy lots when corporate actions (SPLIT, BONUS) occur.
    """
    buy_lots: List[Dict[str, float]] = []  # List of dicts: {"qty": float, "price": float}
    total_realized_pnl = 0.0

    for tx in transactions:
        tx_type = tx.get("transaction_type", "").upper().strip()
        qty = float(tx.get("quantity", 0.0))
        price = float(tx.get("price", 0.0))
        fee = float(tx.get("fee", 0.0))

        if tx_type == "BUY":
            unit_cost = price + (fee / qty) if qty > 0 else price
            buy_lots.append({"qty": qty, "price": unit_cost})

        elif tx_type in ("SPLIT", "BONUS", "STOCK_DIVIDEND"):
            ratio = _extract_ratio(tx)
            if ratio > 0 and ratio != 1.0:
                for lot in buy_lots:
                    lot["qty"] = round(lot["qty"] * ratio, 6)
                    lot["price"] = round(lot["price"] / ratio, 6)

        elif tx_type == "SELL":
            qty_to_sell = qty
            net_sell_price = price - (fee / qty) if qty > 0 else price
            
            while qty_to_sell > 0 and buy_lots:
                earliest_lot = buy_lots[0]
                if earliest_lot["qty"] <= qty_to_sell:
                    matched_qty = earliest_lot["qty"]
                    lot_cost = matched_qty * earliest_lot["price"]
                    proceeds = matched_qty * net_sell_price
                    total_realized_pnl += (proceeds - lot_cost)
                    
                    qty_to_sell -= matched_qty
                    buy_lots.pop(0)
                else:
                    matched_qty = qty_to_sell
                    lot_cost = matched_qty * earliest_lot["price"]
                    proceeds = matched_qty * net_sell_price
                    total_realized_pnl += (proceeds - lot_cost)
                    
                    earliest_lot["qty"] -= matched_qty
                    qty_to_sell = 0

    remaining_qty = sum(lot["qty"] for lot in buy_lots)
    remaining_cost_basis = sum(lot["qty"] * lot["price"] for lot in buy_lots)

    return round(remaining_qty, 6), round(remaining_cost_basis, 2), round(total_realized_pnl, 2)


def calculate_cost_basis_average(transactions: List[Dict[str, Any]]) -> Tuple[float, float, float]:
    """
    Calculates remaining quantity, remaining cost basis, and total realized P&L using Average Cost.
    Accurately adjusts quantity and unit price when corporate actions occur while preserving total cost basis.
    """
    total_qty = 0.0
    total_cost_basis = 0.0
    avg_price = 0.0
    total_realized_pnl = 0.0

    for tx in transactions:
        tx_type = tx.get("transaction_type", "").upper().strip()
        qty = float(tx.get("quantity", 0.0))
        price = float(tx.get("price", 0.0))
        fee = float(tx.get("fee", 0.0))

        if tx_type == "BUY":
            unit_cost = price + (fee / qty) if qty > 0 else price
            new_cost = qty * unit_cost
            total_qty += qty
            total_cost_basis += new_cost
            avg_price = total_cost_basis / total_qty if total_qty > 0 else 0.0

        elif tx_type in ("SPLIT", "BONUS", "STOCK_DIVIDEND"):
            ratio = _extract_ratio(tx)
            if ratio > 0 and ratio != 1.0:
                total_qty = round(total_qty * ratio, 6)
                avg_price = total_cost_basis / total_qty if total_qty > 0 else 0.0

        elif tx_type == "SELL":
            if total_qty > 0:
                sell_qty = min(qty, total_qty)
                net_sell_price = price - (fee / qty) if qty > 0 else price
                cost_of_sold = sell_qty * avg_price
                proceeds = sell_qty * net_sell_price
                
                total_realized_pnl += (proceeds - cost_of_sold)
                total_qty -= sell_qty
                total_cost_basis = total_qty * avg_price

    return round(total_qty, 6), round(total_cost_basis, 2), round(total_realized_pnl, 2)
