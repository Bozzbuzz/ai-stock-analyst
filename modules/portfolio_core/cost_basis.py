"""
Cost Basis Engine (Task W10-6)
Deterministic calculation of inventory cost basis using FIFO and Average Cost methods.
File: modules/portfolio_core/cost_basis.py
"""

import logging
from typing import List, Dict, Any, Tuple

logger = logging.getLogger("modules.portfolio_core.cost_basis")


def calculate_cost_basis_fifo(transactions: List[Dict[str, Any]]) -> Tuple[float, float, float]:
    buy_lots = []  # List of dicts: {"qty": float, "price": float}
    total_realized_pnl = 0.0

    for tx in transactions:
        tx_type = tx.get("transaction_type", "").upper()
        qty = float(tx.get("quantity", 0.0))
        price = float(tx.get("price", 0.0))
        fee = float(tx.get("fee", 0.0))

        if tx_type == "BUY":
            unit_cost = price + (fee / qty) if qty > 0 else price
            buy_lots.append({"qty": qty, "price": unit_cost})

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
    total_qty = 0.0
    total_cost_basis = 0.0
    avg_price = 0.0
    total_realized_pnl = 0.0

    for tx in transactions:
        tx_type = tx.get("transaction_type", "").upper()
        qty = float(tx.get("quantity", 0.0))
        price = float(tx.get("price", 0.0))
        fee = float(tx.get("fee", 0.0))

        if tx_type == "BUY":
            unit_cost = price + (fee / qty) if qty > 0 else price
            new_cost = qty * unit_cost
            total_qty += qty
            total_cost_basis += new_cost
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
