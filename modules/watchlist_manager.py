import json
import os
from modules.scanner import scan_watchlist

WATCHLIST_DIR = "data/watchlists"
HISTORY_DIR = "data/scan_history"


def _watchlist_file(user_id):
    return os.path.join(WATCHLIST_DIR, f"user_{user_id}.json")


def _history_file(user_id):
    return os.path.join(HISTORY_DIR, f"user_{user_id}.json")


def get_watchlist(user_id):
    path = _watchlist_file(user_id)
    if not os.path.exists(path):
        return []
    try:
        with open(path, 'r') as f:
            return json.load(f)
    except Exception:
        return []

def save_watchlist(user_id, watchlist):
    os.makedirs(WATCHLIST_DIR, exist_ok=True)
    with open(_watchlist_file(user_id), 'w') as f:
        json.dump(watchlist, f, indent=4)

def add_ticker(user_id, ticker):
    ticker = ticker.upper().strip()
    if not ticker.endswith(".JK"):
        ticker += ".JK"

    watchlist = get_watchlist(user_id)
    if ticker not in watchlist:
        watchlist.append(ticker)
        save_watchlist(user_id, watchlist)
    return watchlist

def remove_ticker(user_id, ticker):
    ticker = ticker.upper().strip()
    if not ticker.endswith(".JK"):
        ticker += ".JK"

    watchlist = get_watchlist(user_id)
    if ticker in watchlist:
        watchlist.remove(ticker)
        save_watchlist(user_id, watchlist)
    return watchlist

def get_history(user_id):
    path = _history_file(user_id)
    if not os.path.exists(path):
        return {}
    try:
        with open(path, 'r') as f:
            return json.load(f)
    except Exception:
        return {}

def save_history(user_id, history):
    os.makedirs(HISTORY_DIR, exist_ok=True)
    with open(_history_file(user_id), 'w') as f:
        json.dump(history, f, indent=4)

def scan_and_alert(user_id):
    watchlist = get_watchlist(user_id)
    if not watchlist:
        return {"results": [], "alerts": []}

    # Scan all
    results = scan_watchlist(watchlist)

    # Load history for comparison
    history = get_history(user_id)
    alerts = []
    new_history = {}

    for res in results:
        ticker = res["ticker"]
        new_history[ticker] = res

        # Check alerts if we have history
        if ticker in history:
            prev = history[ticker]

            # Alert 1: Recommendation changed
            if res["recommendation"] != prev["recommendation"]:
                alerts.append({
                    "ticker": ticker,
                    "type": "RECOMMENDATION",
                    "message": f"Recommendation changed from {prev['recommendation']} to {res['recommendation']}",
                    "level": "info" if res["recommendation"] in ["BUY", "STRONG BUY"] else "warning"
                })

            # Alert 2: Score up
            if res["score"] > prev["score"]:
                alerts.append({
                    "ticker": ticker,
                    "type": "SCORE_UP",
                    "message": f"Score increased from {prev['score']} to {res['score']}",
                    "level": "success"
                })

        # Alert 3: Price in Buy Zone (Always check, regardless of history)
        price = res["price"]
        buy_high = res.get("buy_high", 0)
        if buy_high > 0 and price <= buy_high:
            # Check if it was already in buy zone to avoid spamming?
            # Or just alert every scan if it's in the zone. We'll alert every time it's in the zone.
            alerts.append({
                "ticker": ticker,
                "type": "BUY_ZONE",
                "message": f"Price (Rp {price:,}) is in the Buy Zone (Max: Rp {buy_high:,})",
                "level": "success"
            })

    # Save new history
    save_history(user_id, new_history)

    return {
        "results": results,
        "alerts": alerts
    }
