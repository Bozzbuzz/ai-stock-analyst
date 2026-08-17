"""
Dividend & Income Calendar Projection Engine (Task W13.2-2)
File: modules/performance/income_calendar.py
"""

import os
import json
import logging
import datetime
from typing import Dict, Any, List, Optional
from database.db import get_db_connection
from modules.portfolio_core.account import get_user_accounts
from modules.portfolio_core.holdings_engine import get_account_holdings

logger = logging.getLogger("modules.performance.income_calendar")

CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "cache")


def get_user_income_calendar(
    user_id: int,
    months_ahead: int = 12,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Computes upcoming 1-12 months dividend and fixed income (Sukuk/Deposito) projections.
    """
    accounts = get_user_accounts(user_id, active_only=True, db_path=db_path)
    all_holdings = []
    for acc in accounts:
        h_list = get_account_holdings(acc["id"], db_path=db_path)
        for h in h_list:
            h["institution_name"] = acc.get("institution_name", "Portfolio Account")
            all_holdings.append(h)

    now = datetime.date.today()
    
    # Generate calendar buckets for next `months_ahead` months
    monthly_buckets = {}
    month_keys = []
    
    for i in range(months_ahead):
        # Calculate year and month
        y = now.year + (now.month - 1 + i) // 12
        m = (now.month - 1 + i) % 12 + 1
        month_key = f"{y}-{m:02d}"
        month_label = datetime.date(y, m, 1).strftime("%b %Y")
        month_keys.append(month_key)
        monthly_buckets[month_key] = {
            "month_key": month_key,
            "month_label": month_label,
            "year": y,
            "month": m,
            "fixed_income_amount": 0.0,
            "equity_dividend_amount": 0.0,
            "total_income": 0.0,
            "events": []
        }

    total_projected_annual = 0.0

    for h in all_holdings:
        asset_class = str(h.get("asset_class", "EQUITY")).upper()
        symbol = str(h.get("symbol", "")).upper()
        qty = float(h.get("quantity", 0.0))
        cur_val = float(h.get("current_value", 0.0))

        if qty <= 0:
            continue

        # 1. FIXED INCOME / DEPOSIT / SUKUK PROJECTION (Certain / Calculated)
        if asset_class in ["DEPOSIT", "BONDS"]:
            # Parse fixed income metadata if available
            meta_raw = h.get("fixed_income_metadata")
            meta = {}
            if meta_raw:
                try:
                    meta = json.loads(meta_raw) if isinstance(meta_raw, str) else meta_raw
                except Exception:
                    meta = {}
            
            coupon_rate = float(meta.get("coupon_rate") or h.get("coupon_rate") or 6.0) # Default ~6% p.a.
            freq = str(meta.get("frequency") or "MONTHLY").upper()

            if freq == "MONTHLY":
                monthly_payout = round(cur_val * (coupon_rate / 100.0) / 12.0, 2)
                for mk in month_keys:
                    monthly_buckets[mk]["fixed_income_amount"] += monthly_payout
                    monthly_buckets[mk]["total_income"] += monthly_payout
                    total_projected_annual += monthly_payout
                    monthly_buckets[mk]["events"].append({
                        "asset_class": "DEPOSIT",
                        "symbol": symbol,
                        "name": h.get("name") or symbol,
                        "type": "Kupon Sukuk / Bunga Deposito",
                        "amount": monthly_payout,
                        "rate_pct": coupon_rate,
                        "is_certain": True,
                        "tag": "Jadwal Tetap"
                    })
            else:
                # Semi-annual / annual fallback
                semi_payout = round(cur_val * (coupon_rate / 100.0) / 2.0, 2)
                for idx, mk in enumerate(month_keys):
                    if idx in [5, 11]:
                        monthly_buckets[mk]["fixed_income_amount"] += semi_payout
                        monthly_buckets[mk]["total_income"] += semi_payout
                        total_projected_annual += semi_payout
                        monthly_buckets[mk]["events"].append({
                            "asset_class": "DEPOSIT",
                            "symbol": symbol,
                            "name": h.get("name") or symbol,
                            "type": "Kupon Semesteran",
                            "amount": semi_payout,
                            "rate_pct": coupon_rate,
                            "is_certain": True,
                            "tag": "Jadwal Tetap"
                        })

        # 2. EQUITY DIVIDEND PROJECTION (Based on historical seasonal dividend schedule)
        elif asset_class == "EQUITY":
            div_schedule = _estimate_equity_dividend_schedule(symbol, qty)
            for item in div_schedule:
                est_month = item["month"]
                est_dps = item["dps"]
                est_payout = round(qty * est_dps, 2)

                if est_payout <= 0:
                    continue

                for mk in month_keys:
                    if monthly_buckets[mk]["month"] == est_month:
                        monthly_buckets[mk]["equity_dividend_amount"] += est_payout
                        monthly_buckets[mk]["total_income"] += est_payout
                        total_projected_annual += est_payout
                        monthly_buckets[mk]["events"].append({
                            "asset_class": "EQUITY",
                            "symbol": symbol,
                            "name": h.get("name") or symbol,
                            "type": item.get("type", "Estimasi Dividen Saham"),
                            "amount": est_payout,
                            "dps": est_dps,
                            "is_certain": False,
                            "tag": "Estimasi / Proyeksi"
                        })

    months_list = [monthly_buckets[k] for k in month_keys]

    return {
        "user_id": user_id,
        "projection_period_months": months_ahead,
        "total_projected_annual_income": round(total_projected_annual, 2),
        "monthly_breakdown": months_list,
        "disclaimer": "Proyeksi dividen saham bersifat estimasi berdasarkan pola historis dan bukan merupakan jaminan pembayaran. Kupon sukuk/deposito dihitung dari nilai pokok dan yield instrumen."
    }


def _estimate_equity_dividend_schedule(symbol: str, quantity: float) -> List[Dict[str, Any]]:
    """
    Estimates typical dividend distribution months and DPS for IDX stocks based on historical patterns.
    """
    clean_sym = symbol.replace(".JK", "").upper().strip()
    
    # Established seasonal dividend profile for top IDX stocks
    # Month numbers: 4=Apr, 5=May, 6=Jun, 7=Jul, 11=Nov, 12=Dec
    typical_idx_patterns = {
        "BBCA": [{"month": 3, "dps": 280.0, "type": "Dividen Final (Estimasi)"}, {"month": 12, "dps": 55.0, "type": "Dividen Interim (Estimasi)"}],
        "BBRI": [{"month": 4, "dps": 208.0, "type": "Dividen Final (Estimasi)"}, {"month": 12, "dps": 135.0, "type": "Dividen Interim (Estimasi)"}],
        "BMRI": [{"month": 5, "dps": 375.0, "type": "Dividen Final (Estimasi)"}, {"month": 1, "dps": 100.0, "type": "Dividen Interim (Estimasi)"}],
        "TLKM": [{"month": 6, "dps": 220.0, "type": "Dividen Final (Estimasi)"}],
        "ASII": [{"month": 5, "dps": 290.0, "type": "Dividen Final (Estimasi)"}, {"month": 10, "dps": 95.0, "type": "Dividen Interim (Estimasi)"}],
        "UNVR": [{"month": 6, "dps": 110.0, "type": "Dividen Final (Estimasi)"}, {"month": 12, "dps": 85.0, "type": "Dividen Interim (Estimasi)"}],
        "ICBP": [{"month": 7, "dps": 260.0, "type": "Dividen Final (Estimasi)"}],
        "ADRO": [{"month": 4, "dps": 120.0, "type": "Dividen Final (Estimasi)"}, {"month": 12, "dps": 140.0, "type": "Dividen Interim (Estimasi)"}],
        "PGAS": [{"month": 6, "dps": 145.0, "type": "Dividen Final (Estimasi)"}],
        "BBNI": [{"month": 3, "dps": 390.0, "type": "Dividen Final (Estimasi)"}]
    }

    if clean_sym in typical_idx_patterns:
        return typical_idx_patterns[clean_sym]

    # Generic fallback: single final dividend in June (~3% yield estimate)
    return [{"month": 6, "dps": 50.0, "type": "Dividen Tahunan (Estimasi)"}]
