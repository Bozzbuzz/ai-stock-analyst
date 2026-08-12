import os
import json
from dataclasses import dataclass
from typing import List, Dict, Any, Optional
import logging

logger = logging.getLogger("scanner.portfolio")

SECTOR_MAPPING_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "sector_mapping.json")

def load_sector_mapping() -> Dict[str, str]:
    if os.path.exists(SECTOR_MAPPING_PATH):
        try:
            with open(SECTOR_MAPPING_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading sector mapping: {str(e)}")
    return {}

@dataclass
class PortfolioItem:
    ticker: str
    weight: float
    allocation_amount: float
    sector: str
    score: int
    risk_score: int

@dataclass
class PortfolioResult:
    total_capital: float
    items: List[PortfolioItem]
    expected_return_score: float
    portfolio_risk_score: float
    stock_hhi: float
    sector_hhi: float
    diversification_score: int
    diversification_label: str
    sector_breakdown: Dict[str, float]

def resolve_sector(ticker: str, info_sector: Optional[str] = None) -> str:
    """
    Priority hierarchy:
    1. Yahoo Finance sector (if non-empty)
    2. Local sector_mapping.json fallback
    3. 'Unknown' (Do NOT guess or assume)
    """
    if info_sector and isinstance(info_sector, str) and info_sector.strip() and info_sector.lower() != "none":
        return info_sector.strip()

    mapping = load_sector_mapping()
    ticker_upper = ticker.upper()

    if ticker_upper in mapping:
        return mapping[ticker_upper]

    # Try matching without suffix .JK
    clean_ticker = ticker_upper.replace(".JK", "") + ".JK"
    if clean_ticker in mapping:
        return mapping[clean_ticker]

    return "Unknown"

def build_portfolio(
    candidates: List[Dict[str, Any]],
    total_capital: float = 100_000_000,
    max_stock_weight: float = 0.30,
    max_sector_weight: float = 0.40
) -> PortfolioResult:
    """
    Builds multi-stock portfolio allocation given selected candidates, capital, and constraints.
    Measures both Stock Concentration AND Sector Concentration for Diversification Score.
    """
    if not candidates:
        return PortfolioResult(
            total_capital=total_capital,
            items=[],
            expected_return_score=0.0,
            portfolio_risk_score=0.0,
            stock_hhi=1.0,
            sector_hhi=1.0,
            diversification_score=0,
            diversification_label="LOW",
            sector_breakdown={}
        )

    num_stocks = len(candidates)
    
    # Equal weight baseline clamped by max_stock_weight
    raw_weight = 1.0 / num_stocks
    target_weight = min(raw_weight, max_stock_weight)
    
    items = []
    total_assigned_weight = 0.0
    sector_weights = {}

    for c in candidates:
        ticker = c.get("Ticker", "UNKNOWN")
        info_sector = c.get("Sector") or c.get("sector")
        sector = resolve_sector(ticker, info_sector)

        score = c.get("SmartScore") or c.get("Score") or c.get("BaseScore") or 50
        risk_score = c.get("RiskScore") or c.get("risk_score") or 50

        w = target_weight
        alloc = total_capital * w
        total_assigned_weight += w

        sector_weights[sector] = sector_weights.get(sector, 0.0) + w

        items.append(PortfolioItem(
            ticker=ticker,
            weight=w,
            allocation_amount=alloc,
            sector=sector,
            score=score,
            risk_score=risk_score
        ))

    # Normalize weights so sum equals 1.0
    if total_assigned_weight > 0:
        for item in items:
            item.weight = round(item.weight / total_assigned_weight, 4)
            item.allocation_amount = round(total_capital * item.weight, 2)
            
        sector_weights = {sec: round(w / total_assigned_weight, 4) for sec, w in sector_weights.items()}

    # Calculate Stock Concentration HHI (sum of w_i^2)
    stock_hhi = sum(item.weight ** 2 for item in items)

    # Calculate Sector Concentration HHI (sum of w_sec^2)
    sector_hhi = sum(w ** 2 for w in sector_weights.values())

    # Combined Concentration Index (40% stock + 60% sector)
    combined_concentration = (0.40 * stock_hhi) + (0.60 * sector_hhi)

    # Convert to 0-100 Diversification Score
    raw_div_score = (1.0 - combined_concentration) * 100.0
    
    # If 100% of portfolio is in a single sector, cap diversification score at 25 (LOW)
    if sector_hhi >= 0.99:
        raw_div_score = min(raw_div_score, 25.0)

    diversification_score = int(round(max(0.0, min(100.0, raw_div_score))))

    if diversification_score >= 70:
        div_label = "HIGH"
    elif diversification_score >= 50:
        div_label = "MODERATE"
    else:
        div_label = "LOW"

    # Weighted Portfolio Expected Return Score & Portfolio Risk Score
    exp_return = sum(item.weight * item.score for item in items)
    port_risk = sum(item.weight * item.risk_score for item in items)

    return PortfolioResult(
        total_capital=total_capital,
        items=items,
        expected_return_score=round(exp_return, 2),
        portfolio_risk_score=round(port_risk, 2),
        stock_hhi=round(stock_hhi, 4),
        sector_hhi=round(sector_hhi, 4),
        diversification_score=diversification_score,
        diversification_label=div_label,
        sector_breakdown=sector_weights
    )
