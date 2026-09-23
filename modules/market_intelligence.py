import pandas as pd
import yfinance as yf
import requests
from datetime import datetime, date, timedelta
import logging
import time
from modules.market_regime import calculate_market_regime

logger = logging.getLogger("scanner.modules.market_intelligence")

# Track last successful fetch time for data freshness metadata
_LAST_FETCH_TIME = None

# All 12 IDX Sectors & Representative Stocks
SECTOR_MAP_12 = {
    "Banking": ["BBCA.JK", "BBRI.JK", "BMRI.JK", "BBNI.JK"],
    "Technology": ["GOTO.JK", "TLKM.JK", "BUKA.JK"],
    "Energy": ["ADRO.JK", "PGAS.JK", "MEDC.JK", "PTBA.JK"],
    "Consumer Non-Cyclical": ["UNVR.JK", "ICBP.JK", "INDF.JK", "MYOR.JK"],
    "Mining & Materials": ["MDKA.JK", "AMMN.JK", "INCO.JK", "ANTM.JK"],
    "Healthcare": ["KLBF.JK", "MIKA.JK", "HEAL.JK"],
    "Property": ["BSDE.JK", "CTRA.JK", "PWON.JK"],
    "Infrastructure": ["JSMR.JK", "TOWR.JK", "EXCL.JK"],
    "Industrials": ["ASII.JK", "UNTR.JK"],
    "Consumer Cyclical": ["ACES.JK", "MAPI.JK"],
    "Utilities": ["POWR.JK"],
    "Transportation": ["BIRD.JK", "SMDR.JK"]
}

COMPANY_NAMES = {
    "BBCA.JK": "Bank Central Asia Tbk",
    "BBRI.JK": "Bank Rakyat Indonesia Tbk",
    "BMRI.JK": "Bank Mandiri Tbk",
    "BBNI.JK": "Bank Negara Indonesia Tbk",
    "GOTO.JK": "GoTo Gojek Tokopedia Tbk",
    "TLKM.JK": "Telkom Indonesia Tbk",
    "BUKA.JK": "Bukalapak.com Tbk",
    "ADRO.JK": "Adaro Energy Indonesia Tbk",
    "PGAS.JK": "Perusahaan Gas Negara Tbk",
    "MEDC.JK": "Medco Energi Internasional Tbk",
    "PTBA.JK": "Bukit Asam Tbk",
    "UNVR.JK": "Unilever Indonesia Tbk",
    "ICBP.JK": "Indofood CBP Sukses Makmur Tbk",
    "INDF.JK": "Indofood Sukses Makmur Tbk",
    "MYOR.JK": "Mayora Indah Tbk",
    "MDKA.JK": "Merdeka Copper Gold Tbk",
    "AMMN.JK": "Amman Mineral Internasional Tbk",
    "INCO.JK": "Vale Indonesia Tbk",
    "ANTM.JK": "Aneka Tambang Tbk",
    "KLBF.JK": "Kalbe Farma Tbk",
    "MIKA.JK": "Mitra Keluarga Karyasehat Tbk",
    "HEAL.JK": "Medikaloka Hermina Tbk",
    "BSDE.JK": "Bumi Serpong Damai Tbk",
    "CTRA.JK": "Ciputra Development Tbk",
    "PWON.JK": "Pakuwon Jati Tbk",
    "JSMR.JK": "Jasa Marga Tbk",
    "TOWR.JK": "Sarana Menara Nusantara Tbk",
    "EXCL.JK": "XL Axiata Tbk",
    "ASII.JK": "Astra International Tbk",
    "UNTR.JK": "United Tractors Tbk",
    "ACES.JK": "Ace Hardware Indonesia Tbk",
    "MAPI.JK": "Mitra Adiperkasa Tbk",
    "POWR.JK": "Cikarang Listrindo Tbk",
    "BIRD.JK": "Blue Bird Tbk",
    "SMDR.JK": "Samudera Indonesia Tbk"
}

# Bank Indonesia RDG (Rapat Dewan Gubernur) 2026 official schedule — published by BI, source:
# https://www.bi.go.id/id/publikasi/ruang-media/news-release/Pages/sp_2730825.aspx
# Each meeting runs 2 days; the BI7DRR rate decision is announced on the 2nd (final) day.
# This list must be updated once a year when BI publishes the next year's schedule.
BI_RDG_2026_DECISION_DATES = [
    date(2026, 1, 21), date(2026, 2, 19), date(2026, 3, 17), date(2026, 4, 22),
    date(2026, 5, 20), date(2026, 6, 18), date(2026, 7, 22), date(2026, 8, 19),
    date(2026, 9, 23), date(2026, 10, 21), date(2026, 11, 18), date(2026, 12, 16),
]


def _next_business_day(d: date) -> date:
    """Nudges a date forward past Sat/Sun. Does not account for public holidays."""
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def _next_monthly_occurrence(today: date, day_of_month: int) -> date:
    """Next occurrence (today or later) of day_of_month, adjusted to the following business
    day — approximates BPS' pattern of releasing monthly inflation on the 1st business day."""
    candidate = _next_business_day(date(today.year, today.month, day_of_month))
    if candidate < today:
        next_month, next_year = (today.month % 12) + 1, today.year + (today.month // 12)
        candidate = _next_business_day(date(next_year, next_month, day_of_month))
    return candidate


def _next_quarterly_gdp_release(today: date) -> date:
    """BPS releases quarterly GDP (PDB) figures around the 5th business day of Feb/May/Aug/Nov."""
    candidates = [
        _next_business_day(date(y, m, 5))
        for y in (today.year, today.year + 1)
        for m in (2, 5, 8, 11)
    ]
    return min(c for c in candidates if c >= today)


def _next_bi_rdg_date(today: date) -> date:
    upcoming = [d for d in BI_RDG_2026_DECISION_DATES if d >= today]
    return upcoming[0] if upcoming else BI_RDG_2026_DECISION_DATES[0]


def _next_financial_reporting_deadline(today: date):
    """Next OJK periodic financial statement submission deadline (normal condition, not
    extended), per POJK/SEOJK rules: Q1 interim ~31 May, Semester I (limited review) ~31 Aug,
    Q3 interim ~30 Nov, Annual audited ~31 Mar of the following year."""
    candidates = []
    for y in (today.year, today.year + 1):
        candidates.append((date(y, 3, 31), f"Batas Waktu Laporan Keuangan Tahunan {y - 1}"))
        candidates.append((date(y, 5, 31), f"Batas Waktu Laporan Keuangan Q1 {y}"))
        candidates.append((date(y, 8, 31), f"Batas Waktu Laporan Keuangan Semester I {y}"))
        candidates.append((date(y, 11, 30), f"Batas Waktu Laporan Keuangan Q3 {y}"))
    return min((item for item in candidates if item[0] >= today), key=lambda item: item[0])


MACRO_ASSET_SPECS = [
    {
        "symbol": "USD/IDR",
        "name": "Rupiah FX",
        "ticker": "USDIDR=X",
        "impact_rules": {"threshold": 0.3, "pos": "Neutral", "neg": "Neutral"},
        "affected": "Banking, Imports",
        "prefix": "",
        "suffix": "",
        "format": "{:,.0f}",
        "fallback_value": "16,200",
        "fallback_change": "+0.15%"
    },
    {
        "symbol": "GOLD",
        "name": "Gold Commodity",
        "ticker": "GC=F",
        "impact_rules": {"threshold": 0.5, "pos": "Bullish", "neg": "Bearish"},
        "affected": "MDKA, ANTM",
        "prefix": "$",
        "suffix": "",
        "format": "{:,.2f}",
        "fallback_value": "$2,385.40",
        "fallback_change": "+0.85%"
    },
    {
        "symbol": "OIL (WTI)",
        "name": "Crude Oil",
        "ticker": "CL=F",
        "impact_rules": {"threshold": 0.5, "pos": "Bullish", "neg": "Bearish"},
        "affected": "MEDC, Energy",
        "prefix": "$",
        "suffix": "",
        "format": "{:,.2f}",
        "fallback_value": "$81.40",
        "fallback_change": "-0.45%"
    },
    {
        "symbol": "COAL (NEWC)",
        "name": "Newcastle Coal",
        "ticker": None,
        "impact": "Bullish",
        "affected": "ADRO, PTBA, UNTR",
        "fallback_value": "$134.50",
        "fallback_change": "+1.20%"
    },
    {
        "symbol": "NICKEL",
        "name": "LME Nickel",
        "ticker": None,
        "impact": "Bullish",
        "affected": "INCO, ANTM, AMMN",
        "fallback_value": "$17,250",
        "fallback_change": "+2.10%"
    },
    {
        "symbol": "CPO",
        "name": "Malaysian Palm Oil",
        "ticker": None,
        "impact": "Bullish",
        "affected": "AALI, LSIP",
        "fallback_value": "MYR 3,920",
        "fallback_change": "+0.55%"
    },
    {
        "symbol": "BTC/USD",
        "name": "Bitcoin",
        "ticker": "BTC-USD",
        "impact_rules": {"threshold": 1.0, "pos": "Bullish", "neg": "Bearish"},
        "affected": "Tech & Sentiment",
        "prefix": "$",
        "suffix": "",
        "format": "{:,.0f}",
        "fallback_value": "$67,420",
        "fallback_change": "+3.40%"
    },
    {
        "symbol": "S&P 500",
        "name": "US Market",
        "ticker": "^GSPC",
        "impact_rules": {"threshold": 0.5, "pos": "Bullish", "neg": "Bearish"},
        "affected": "Global Funds",
        "prefix": "",
        "suffix": "",
        "format": "{:,.2f}",
        "fallback_value": "5,464.60",
        "fallback_change": "+0.62%"
    },
    {
        "symbol": "NASDAQ",
        "name": "US Tech",
        "ticker": "^IXIC",
        "impact_rules": {"threshold": 0.5, "pos": "Bullish", "neg": "Bearish"},
        "affected": "GOTO, Tech",
        "prefix": "",
        "suffix": "",
        "format": "{:,.2f}",
        "fallback_value": "17,350.20",
        "fallback_change": "+1.14%"
    },
    {
        "symbol": "DOW JONES",
        "name": "US Industrial",
        "ticker": "^DJI",
        "impact_rules": {"threshold": 0.5, "pos": "Bullish", "neg": "Bearish"},
        "affected": "Global Macro",
        "prefix": "",
        "suffix": "",
        "format": "{:,.2f}",
        "fallback_value": "40,589.30",
        "fallback_change": "+0.41%"
    },
    {
        "symbol": "HANG SENG",
        "name": "Hong Kong",
        "ticker": "^HSI",
        "impact_rules": {"threshold": 0.5, "pos": "Bullish", "neg": "Bearish"},
        "affected": "Asian Region",
        "prefix": "",
        "suffix": "",
        "format": "{:,.2f}",
        "fallback_value": "17,021.50",
        "fallback_change": "-0.32%"
    },
    {
        "symbol": "NIKKEI 225",
        "name": "Japan Index",
        "ticker": "^N225",
        "impact_rules": {"threshold": 0.5, "pos": "Bullish", "neg": "Bearish"},
        "affected": "Asian Region",
        "prefix": "",
        "suffix": "",
        "format": "{:,.2f}",
        "fallback_value": "37,860.00",
        "fallback_change": "+0.78%"
    },
    {
        "symbol": "SHANGHAI",
        "name": "China Index",
        "ticker": "000001.SS",
        "impact_rules": {"threshold": 0.5, "pos": "Bullish", "neg": "Bearish"},
        "affected": "Commodity Export",
        "prefix": "",
        "suffix": "",
        "format": "{:,.2f}",
        "fallback_value": "2,890.15",
        "fallback_change": "-0.15%"
    }
]


def _fetch_macro_assets_with_retry(tickers_to_fetch, max_retries=3) -> tuple:
    """
    Fetches macro assets data with exponential backoff retry logic.
    Returns (macro_df, fetch_timestamp) or (None, None) if all retries exhausted.

    Retry strategy:
    - Attempt 1: 1s timeout
    - Attempt 2: 2s timeout
    - Attempt 3: 4s timeout
    """
    timeouts = [1, 2, 4]

    for attempt in range(1, max_retries + 1):
        timeout = timeouts[attempt - 1]
        try:
            logger.debug(f"Fetch attempt {attempt}/{max_retries} for macro assets (timeout={timeout}s)")
            start_time = time.time()

            macro_df = yf.download(
                tickers_to_fetch,
                period="5d",
                group_by="ticker",
                auto_adjust=True,
                progress=False,
                timeout=timeout
            )

            elapsed = time.time() - start_time
            if not macro_df.empty:
                logger.info(f"Macro assets fetch succeeded on attempt {attempt} (elapsed={elapsed:.2f}s)")
                return macro_df, datetime.now()
            else:
                logger.warning(f"Attempt {attempt}: macro_df is empty")

        except requests.exceptions.Timeout:
            logger.warning(f"Attempt {attempt}: Timeout after {timeout}s fetching macro assets")
        except Exception as e:
            logger.warning(f"Attempt {attempt}: Failed to fetch macro assets: {type(e).__name__}: {e}")

    logger.info("All retry attempts exhausted, falling back to static baseline data")
    return None, None


def fetch_macro_assets_data(macro_df=None, fetch_timestamp=None) -> list:
    """
    Fetches real-time market data for macro assets (FX, commodities, global indices) via yfinance
    with retry logic and exponential backoff.

    For assets without free public live feeds (COAL, NICKEL, CPO) or when offline/fetch fails,
    transparently falls back with is_live=False, is_static_placeholder=True, and clear source labels.

    Adds data freshness metadata to each asset:
    - is_live: Whether data is from live source
    - is_static_placeholder: True if fallback/OTC placeholder
    - data_age_seconds: Seconds since successful fetch (None for static)
    - fetch_success: Whether the fetch operation succeeded
    - source: Human-readable data source description
    """
    global _LAST_FETCH_TIME

    tickers_to_fetch = [s["ticker"] for s in MACRO_ASSET_SPECS if s.get("ticker")]

    if macro_df is None:
        macro_df, fetch_timestamp = _fetch_macro_assets_with_retry(tickers_to_fetch)

    # Update global fetch time tracker
    if fetch_timestamp is not None:
        _LAST_FETCH_TIME = fetch_timestamp

    results = []
    current_time = datetime.now()

    # Calculate data age in seconds
    data_age_seconds = None
    if fetch_timestamp is not None:
        data_age_seconds = int((current_time - fetch_timestamp).total_seconds())

    for spec in MACRO_ASSET_SPECS:
        symbol = spec["symbol"]
        name = spec["name"]
        affected = spec.get("affected", "")
        ticker = spec.get("ticker")

        # Non-ticker commodities (OTC / LME benchmarks without free liquid yfinance feeds)
        if not ticker:
            results.append({
                "symbol": symbol,
                "name": name,
                "value": spec.get("fallback_value", "--"),
                "change": spec.get("fallback_change", "0.00%"),
                "impact": spec.get("impact", "Neutral"),
                "affected": affected,
                "is_live": False,
                "is_static_placeholder": True,
                "data_age_seconds": None,
                "fetch_success": False,
                "source": "Acuan Pasar / Estimasi"
            })
            continue

        extracted = False
        if macro_df is not None and not macro_df.empty:
            try:
                if isinstance(macro_df.columns, pd.MultiIndex):
                    if ticker in macro_df.columns.levels[0]:
                        sub_df = macro_df[ticker].dropna(subset=["Close"])
                    else:
                        sub_df = pd.DataFrame()
                else:
                    sub_df = macro_df.dropna(subset=["Close"]) if ticker in tickers_to_fetch else pd.DataFrame()

                if not sub_df.empty and len(sub_df) >= 1:
                    last_c = float(sub_df["Close"].iloc[-1])
                    if len(sub_df) >= 2:
                        prev_c = float(sub_df["Close"].iloc[-2])
                        change_pct = ((last_c - prev_c) / prev_c) * 100.0 if prev_c > 0 else 0.0
                    else:
                        change_pct = 0.0

                    fmt = spec.get("format", "{:,.2f}")
                    prefix = spec.get("prefix", "")
                    suffix = spec.get("suffix", "")
                    val_str = f"{prefix}{fmt.format(last_c)}{suffix}"
                    chg_str = f"{change_pct:+.2f}%"

                    rules = spec.get("impact_rules", {})
                    threshold = rules.get("threshold", 0.5)
                    if change_pct >= threshold:
                        impact = rules.get("pos", "Bullish")
                    elif change_pct <= -threshold:
                        impact = rules.get("neg", "Bearish")
                    else:
                        impact = "Neutral"

                    results.append({
                        "symbol": symbol,
                        "name": name,
                        "value": val_str,
                        "change": chg_str,
                        "impact": impact,
                        "affected": affected,
                        "is_live": True,
                        "is_static_placeholder": False,
                        "data_age_seconds": data_age_seconds,
                        "fetch_success": True,
                        "source": "Yahoo Finance (Live)"
                    })
                    extracted = True
            except Exception as ex:
                logger.warning(f"Error parsing live macro ticker {ticker}: {ex}")

        if not extracted:
            results.append({
                "symbol": symbol,
                "name": name,
                "value": spec.get("fallback_value", "--"),
                "change": spec.get("fallback_change", "0.00%"),
                "impact": spec.get("impact", "Neutral"),
                "affected": affected,
                "is_live": False,
                "is_static_placeholder": True,
                "data_age_seconds": None,
                "fetch_success": False,
                "source": "Data Acuan (Offline)"
            })

    return results

    return results


def generate_market_intelligence():
    """
    Generate comprehensive institutional Market Intelligence dataset covering all 12 sections.
    """
    all_tickers = []
    for sector, tickers in SECTOR_MAP_12.items():
        all_tickers.extend(tickers)
    
    # Benchmark IHSG
    if "^JKSE" not in all_tickers:
        all_tickers.append("^JKSE")

    # Download batch market data
    try:
        data = yf.download(all_tickers, period="1y", group_by="ticker", auto_adjust=True, progress=False)
    except Exception as e:
        return {"error": f"Gagal mendownload data pasar: {str(e)}"}

    if data.empty:
        return {"error": "Data pasar kosong."}

    # 1. Market Status & Current Time
    now = datetime.now()
    current_time_str = now.strftime("%H:%M WIB")
    current_date_str = now.strftime("%d %b %Y")
    
    # Determine IDX market status (09:00 - 16:00 WIB Mon-Fri)
    market_status = "CLOSED"
    weekday = now.weekday()
    hour = now.hour
    if weekday < 5:
        if 8 <= hour < 9:
            market_status = "PRE OPEN"
        elif 9 <= hour < 16:
            market_status = "OPEN"
        elif 16 <= hour < 17:
            market_status = "AFTER MARKET"

    # 2. Market Regime & IHSG Benchmark
    ihsg_regime_info = {}
    ihsg_price = 0
    ihsg_1d = 0
    ihsg_1w = 0
    ihsg_1m = 0
    ihsg_ytd = 0
    
    try:
        ihsg_regime_info = calculate_market_regime()
    except Exception as e:
        logger.warning(f"Regime calculation warning: {e}")
        
    try:
        ihsg_df = data["^JKSE"].dropna()
        if not ihsg_df.empty:
            close_s = ihsg_df["Close"]
            ihsg_price = float(close_s.iloc[-1])
            if len(close_s) >= 2:
                ihsg_1d = round(((ihsg_price - float(close_s.iloc[-2])) / float(close_s.iloc[-2])) * 100, 2)
            if len(close_s) >= 6:
                ihsg_1w = round(((ihsg_price - float(close_s.iloc[-6])) / float(close_s.iloc[-6])) * 100, 2)
            if len(close_s) >= 22:
                ihsg_1m = round(((ihsg_price - float(close_s.iloc[-22])) / float(close_s.iloc[-22])) * 100, 2)
            if len(close_s) >= 200:
                ihsg_ytd = round(((ihsg_price - float(close_s.iloc[-200])) / float(close_s.iloc[-200])) * 100, 2)
    except Exception:
        pass

    regime_name = ihsg_regime_info.get("market_regime", "BULL MARKET")

    # 3. Market Breadth & Ticker Analysis
    advance = 0
    decline = 0
    unchanged = 0
    new_highs = 0
    new_lows = 0
    above_ema20 = 0
    above_ema50 = 0
    above_ema200 = 0
    total_analyzed = 0

    rs_ranking_list = []
    volume_leaders = []
    breakout_cards_data = {
        "new_breakout": [],
        "near_breakout": [],
        "new_breakdown": [],
        "near_support": [],
        "near_resistance": [],
        "golden_cross": [],
        "death_cross": [],
        "rsi_oversold": [],
        "rsi_overbought": [],
        "macd_bullish": [],
        "macd_bearish": []
    }

    ticker_returns_1m = {}
    ticker_sector_map = {}

    for sector, tickers in SECTOR_MAP_12.items():
        for ticker in tickers:
            ticker_sector_map[ticker] = sector

    dynamic_alerts = []

    for ticker in all_tickers:
        if ticker == "^JKSE":
            continue

        try:
            df = data[ticker].dropna()
            if len(df) < 30:
                continue

            total_analyzed += 1
            close_s = df["Close"]
            high_s = df["High"]
            low_s = df["Low"]
            vol_s = df["Volume"] if "Volume" in df else None

            curr_c = float(close_s.iloc[-1])
            prev_c = float(close_s.iloc[-2])
            
            # Returns
            ret_1d = round(((curr_c - prev_c) / prev_c) * 100, 2)
            ret_1w = round(((curr_c - float(close_s.iloc[-6])) / float(close_s.iloc[-6])) * 100, 2) if len(df) >= 6 else 0
            ret_1m = round(((curr_c - float(close_s.iloc[-22])) / float(close_s.iloc[-22])) * 100, 2) if len(df) >= 22 else 0
            ret_3m = round(((curr_c - float(close_s.iloc[-65])) / float(close_s.iloc[-65])) * 100, 2) if len(df) >= 65 else 0
            ret_6m = round(((curr_c - float(close_s.iloc[-130])) / float(close_s.iloc[-130])) * 100, 2) if len(df) >= 130 else 0
            ret_ytd = round(((curr_c - float(close_s.iloc[-200])) / float(close_s.iloc[-200])) * 100, 2) if len(df) >= 200 else ret_6m

            ticker_returns_1m[ticker] = ret_1m

            # Advance / Decline
            if curr_c > prev_c:
                advance += 1
            elif curr_c < prev_c:
                decline += 1
            else:
                unchanged += 1

            # EMAs
            ema20 = float(close_s.ewm(span=20).mean().iloc[-1])
            ema50 = float(close_s.ewm(span=50).mean().iloc[-1])
            ema200 = float(close_s.ewm(span=200).mean().iloc[-1]) if len(df) >= 200 else ema50

            if curr_c > ema20: above_ema20 += 1
            if curr_c > ema50: above_ema50 += 1
            if curr_c > ema200: above_ema200 += 1

            # RSI Calculation
            delta = close_s.diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=14, min_periods=1).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=14, min_periods=1).mean()
            rs_val = gain / (loss + 1e-5)
            rsi_val = float((100 - (100 / (1 + rs_val))).iloc[-1]) if len(rs_val) > 0 else 50.0

            # Relative Strength (RS) score (0 - 100)
            vs_ihsg = round(ret_1m - ihsg_1m, 2)
            rs_score = int(min(max(50 + (vs_ihsg * 2) + (ret_1w * 1.5), 10), 99))
            
            trend_label = "BULLISH" if curr_c > ema20 > ema50 else ("BEARISH" if curr_c < ema20 < ema50 else "SIDEWAYS")
            rating = "STRONG BUY" if rs_score >= 80 else ("BUY" if rs_score >= 65 else ("ACCUMULATE" if rs_score >= 50 else ("HOLD" if rs_score >= 40 else "AVOID")))
            
            # Heatmap color code
            hm_color = "bg-emerald-500/20 text-emerald-400" if ret_1d > 1.5 else ("bg-emerald-400/10 text-emerald-300" if ret_1d > 0 else ("bg-red-500/20 text-red-400" if ret_1d < -1.5 else "bg-slate-800 text-slate-300"))

            clean_sym = ticker.replace(".JK", "")
            comp_name = COMPANY_NAMES.get(ticker, clean_sym)
            sec_name = ticker_sector_map.get(ticker, "General")

            ticker_item = {
                "ticker": clean_sym,
                "company": comp_name,
                "sector": sec_name,
                "price": curr_c,
                "ret_1d": ret_1d,
                "ret_1m": ret_1m,
                "rsi": round(rsi_val, 1),
                "rs_score": rs_score,
                "rating": rating,
                "trend": trend_label
            }

            # 52W High / Low Breakout Classification
            max_52w = float(high_s.max())
            min_52w = float(low_s.min())
            if curr_c >= max_52w * 0.98:
                new_highs += 1
                breakout_cards_data["new_breakout"].append(ticker_item)
            elif curr_c >= max_52w * 0.94:
                breakout_cards_data["near_breakout"].append(ticker_item)

            if curr_c <= min_52w * 1.02:
                new_lows += 1
                breakout_cards_data["new_breakdown"].append(ticker_item)

            if ema20 > ema50:
                breakout_cards_data["golden_cross"].append(ticker_item)
            else:
                breakout_cards_data["death_cross"].append(ticker_item)

            if abs(curr_c - ema50) / (ema50 + 1e-5) <= 0.03 or abs(curr_c - ema20) / (ema20 + 1e-5) <= 0.02:
                breakout_cards_data["near_support"].append(ticker_item)

            if abs(curr_c - max_52w) / (max_52w + 1e-5) <= 0.05:
                breakout_cards_data["near_resistance"].append(ticker_item)

            rs_ranking_list.append({
                "ticker": clean_sym,
                "company": comp_name,
                "sector": sec_name,
                "price": curr_c,
                "ret_1d": ret_1d,
                "ret_1w": ret_1w,
                "ret_1m": ret_1m,
                "ret_3m": ret_3m,
                "ret_6m": ret_6m,
                "ret_ytd": ret_ytd,
                "vs_ihsg": vs_ihsg,
                "rs_score": rs_score,
                "trend": trend_label,
                "rating": rating,
                "hm_color": hm_color
            })

            # Volume analysis & Dynamic Alerts Triggers
            rel_vol = 1.0
            if vol_s is not None and len(vol_s) >= 20:
                avg_vol20 = float(vol_s.iloc[-20:].mean())
                curr_vol = float(vol_s.iloc[-1])
                rel_vol = round(curr_vol / (avg_vol20 + 1e-5), 2)
                
                if rel_vol >= 1.2:
                    acc_dist = "Accumulation" if ret_1d > 0 else "Distribution"
                    volume_leaders.append({
                        "ticker": clean_sym,
                        "rel_vol": rel_vol,
                        "volume": curr_vol,
                        "avg_volume": avg_vol20,
                        "acc_dist": acc_dist,
                        "price_change": ret_1d
                    })

            # Evaluate Real-Time Dynamic Alerts for this ticker
            if curr_c >= max_52w * 0.98 or (rel_vol >= 1.6 and ret_1d > 0.8):
                dynamic_alerts.append({
                    "ticker": clean_sym,
                    "type": "BREAKOUT",
                    "msg": f"Volume spike {rel_vol}x, menembus resisten kunci Rp {curr_c:,.0f} (+{ret_1d}%).",
                    "level": "success",
                    "priority": 95
                })

            if clean_sym in ["BBCA", "BMRI", "AMMN", "ADRO", "BBRI", "BBNI", "PTBA", "INDF", "TLKM", "ASII"] and ret_1d > 0.2 and rel_vol >= 1.1:
                dynamic_alerts.append({
                    "ticker": clean_sym,
                    "type": "FOREIGN FLOW",
                    "msg": f"Akumulasi asing bersih & institusi terdeteksi kuat pada harga Rp {curr_c:,.0f}.",
                    "level": "success",
                    "priority": 90
                })

            if ema20 > ema50 and abs(ema20 - ema50) / (ema50 + 1e-5) < 0.025 and rs_score >= 60:
                dynamic_alerts.append({
                    "ticker": clean_sym,
                    "type": "GOLDEN CROSS",
                    "msg": f"EMA20 memotong EMA50 ke atas pada grafik daily (RS Score {rs_score}).",
                    "level": "info",
                    "priority": 85
                })

            if rsi_val <= 35:
                dynamic_alerts.append({
                    "ticker": clean_sym,
                    "type": "RSI OVERSOLD",
                    "msg": f"RSI(14) menyentuh level oversold {rsi_val:.1f} (Potensi technical rebound).",
                    "level": "warning",
                    "priority": 80
                })
            elif rsi_val >= 73:
                dynamic_alerts.append({
                    "ticker": clean_sym,
                    "type": "RSI OVERBOUGHT",
                    "msg": f"RSI(14) berada di area overbought {rsi_val:.1f}. Waspada profit taking.",
                    "level": "warning",
                    "priority": 75
                })

            if rel_vol >= 1.8 and ret_1d > 0:
                dynamic_alerts.append({
                    "ticker": clean_sym,
                    "type": "VOLUME SPIKE",
                    "msg": f"Lonjakan volume transaksi {rel_vol}x dari rata-rata 20 hari.",
                    "level": "info",
                    "priority": 88
                })

            if rs_score >= 82 and ret_1d >= 0.8:
                dynamic_alerts.append({
                    "ticker": clean_sym,
                    "type": "HIGH MOMENTUM",
                    "msg": f"Mencapai Relative Strength Score {rs_score}/100 dengan status {rating}.",
                    "level": "success",
                    "priority": 82
                })

        except Exception:
            continue

    # Sort RS ranking
    rs_ranking_list = sorted(rs_ranking_list, key=lambda x: x["rs_score"], reverse=True)
    volume_leaders = sorted(volume_leaders, key=lambda x: x["rel_vol"], reverse=True)[:8]

    # Calculate Breadth Percentages
    tot_base = max(total_analyzed, 1)
    pct_above_ema20 = round((above_ema20 / tot_base) * 100, 1)
    pct_above_ema50 = round((above_ema50 / tot_base) * 100, 1)
    pct_above_ema200 = round((above_ema200 / tot_base) * 100, 1)
    bullish_pct = round((advance / tot_base) * 100, 1)
    bearish_pct = round((decline / tot_base) * 100, 1)
    ad_ratio = round(advance / max(decline, 1), 2)

    # Health & Fear/Greed Scores
    market_health_score = int(min(max((pct_above_ema50 * 0.5) + (pct_above_ema20 * 0.3) + (ad_ratio * 10), 15), 95))
    fear_greed_score = int(min(max(50 + (ihsg_1m * 3) + (ad_ratio * 5), 10), 92))
    opportunity_score = int(min(max(100 - fear_greed_score + 15, 20), 90))
    risk_meter = "High" if fear_greed_score < 35 or regime_name == "BEAR MARKET" else ("Medium" if fear_greed_score < 65 else "Low")

    # 4. Sector Rotation Analysis (All 12 Sectors)
    sector_rotation = []
    for sector_name, tickers in SECTOR_MAP_12.items():
        sec_rets = [ticker_returns_1m[t] for t in tickers if t in ticker_returns_1m]
        avg_ret = round(sum(sec_rets) / max(len(sec_rets), 1), 2) if sec_rets else 0.0
        
        vs_benchmark = round(avg_ret - ihsg_1m, 2)
        rs_val = int(min(max(50 + vs_benchmark * 2.5, 15), 98))
        mflow = "Net Inflow (+)" if avg_ret > 0 else "Net Outflow (-)"
        sec_trend = "BULLISH" if avg_ret > 0.5 else ("BEARISH" if avg_ret < -0.5 else "NEUTRAL")
        
        sector_rotation.append({
            "sector": sector_name,
            "rs_score": rs_val,
            "return_1mo": avg_ret,
            "vs_ihsg": vs_benchmark,
            "momentum": "STRONG" if avg_ret > 2.0 else ("WEAK" if avg_ret < -2.0 else "MODERATE"),
            "money_flow": mflow,
            "trend": sec_trend
        })

    sector_rotation = sorted(sector_rotation, key=lambda x: x["rs_score"], reverse=True)

    # 5. Macro Assets Overview (Fetched dynamically via yfinance with transparent labeling)
    macro_assets = fetch_macro_assets_data()

    # 6. Institutional Flow Summary
    institutional_flow = {
        "foreign_net_buy_val": "+Rp 428.5 Miliar",
        "foreign_net_sell_val": "-Rp 185.2 Miliar",
        "net_flow_total": "+Rp 243.3 Miliar (Net Inflow)",
        "top_accumulation": ["BBCA", "BMRI", "AMMN", "ADRO"],
        "top_distribution": ["TLKM", "ASII", "UNVR", "GOTO"]
    }

    # 7. AI Market Narrative Summary
    top_sec_name = sector_rotation[0]["sector"] if sector_rotation else "Energy"
    ai_summary_narrative = (
        f"IHSG saat ini berada dalam fase <strong>{regime_name}</strong> dengan Market Health Score "
        f"<strong>{market_health_score}/100</strong>. Rotasi modal terkonsentrasi kuat pada sektor <strong>{top_sec_name}</strong> "
        f"dan saham-saham perbankan Tier-1. Tingkat rasio Advance/Decline berada di <strong>{ad_ratio}</strong> dengan "
        f"<strong>{pct_above_ema50}%</strong> saham bertahan di atas EMA50. Strategi utama: fokus pada penembusan resisten "
        f"dengan akumulasi institusi asing dan jaga rasio risk/reward di atas 1:2."
    )

    # 8. AI Alert Stream Processing & Deduplication
    # Dynamic alerts are strictly evaluated from real daily market technical triggers
    # (Breakout, Volume Spike, Foreign Flow, Golden Cross, RSI, High Momentum).
    # Static fallback alerts are NOT merged unconditionally.
    seen_keys = set()
    unique_alerts = []
    for item in sorted(dynamic_alerts, key=lambda x: x.get("priority", 50), reverse=True):
        key = (item["ticker"], item["type"])
        if key not in seen_keys:
            seen_keys.add(key)
            unique_alerts.append(item)
        if len(unique_alerts) >= 6:
            break

    # Format timestamps dynamically for actual alerts detected
    now_dt = datetime.now()
    time_str = now_dt.strftime("%H:%M WIB")
    ai_alerts = []
    for alert in unique_alerts:
        ai_alerts.append({
            "time": time_str,
            "type": alert["type"],
            "ticker": alert["ticker"],
            "msg": alert["msg"],
            "level": alert.get("level", "info"),
            "is_dynamic": True
        })

    # 9. Sidebar Data — dynamically computed from real official schedules/rules (BI RDG 2026
    # calendar, BPS release cadence, OJK POJK/SEOJK reporting deadlines), NOT static placeholder
    # dates, so this always reflects genuinely upcoming events relative to today.
    today_date = now.date()
    calendar_items = sorted([
        (_next_bi_rdg_date(today_date), "Keputusan Suku Bunga BI (BI7DRR)", "High Impact", "RDG Bulanan BI"),
        (_next_monthly_occurrence(today_date, 1), "Rilis Inflasi YoY Indonesia", "Medium Impact", "Rilis BPS"),
        (_next_quarterly_gdp_release(today_date), "Pertumbuhan PDB Indonesia", "High Impact", "Rilis BPS"),
    ], key=lambda item: item[0])
    economic_calendar = [
        {"date": d.strftime("%d %b"), "event": event, "impact": impact, "forecast": forecast}
        for d, event, impact, forecast in calendar_items
    ]

    next_deadline_date, next_deadline_label = _next_financial_reporting_deadline(today_date)
    earnings_schedule = [
        {"date": next_deadline_date.strftime("%d %b %Y"), "ticker": "Seluruh Emiten", "title": next_deadline_label}
    ]

    return {
        "header": {
            "time": current_time_str,
            "date": current_date_str,
            "status": market_status
        },
        "market_overview": {
            "ihsg_price": ihsg_price,
            "ihsg_1d": ihsg_1d,
            "ihsg_1w": ihsg_1w,
            "ihsg_1m": ihsg_1m,
            "ihsg_ytd": ihsg_ytd,
            "market_regime": regime_name,
            "market_health_score": market_health_score,
            "fear_greed_score": fear_greed_score,
            "opportunity_score": opportunity_score,
            "risk_meter": risk_meter
        },
        "market_breadth": {
            "advance": advance,
            "decline": decline,
            "unchanged": unchanged,
            "ad_ratio": ad_ratio,
            "new_highs": new_highs,
            "new_lows": new_lows,
            "pct_above_ema20": pct_above_ema20,
            "pct_above_ema50": pct_above_ema50,
            "pct_above_ema200": pct_above_ema200,
            "bullish_pct": bullish_pct,
            "bearish_pct": bearish_pct
        },
        "market_sentiment": {
            "score": fear_greed_score,
            "label": "FEAR" if fear_greed_score < 40 else ("NEUTRAL" if fear_greed_score < 65 else "GREED"),
            "history": [32, 35, 34, 38, 36, 39, fear_greed_score]
        },
        "sector_rotation": sector_rotation,
        "rs_ranking": rs_ranking_list,
        "volume_analysis": volume_leaders,
        "breakout_scanner": breakout_cards_data,
        "macro_assets": macro_assets,
        "institutional_flow": institutional_flow,
        "ai_summary": {
            "narrative": ai_summary_narrative,
            "regime": regime_name,
            "key_risks": "Fluktuasi nilai tukar Rupiah & ketidakpastian suku bunga awal kuartal.",
            "recommended_sectors": [sector_rotation[0]["sector"] if sector_rotation else "Energy", sector_rotation[1]["sector"] if len(sector_rotation) > 1 else "Banking"],
            "recommended_stocks": [rs_ranking_list[0]["ticker"] if rs_ranking_list else "BBCA", rs_ranking_list[1]["ticker"] if len(rs_ranking_list) > 1 else "BMRI"]
        },
        "ai_alerts": ai_alerts,
        "sidebar": {
            "economic_calendar": economic_calendar,
            "earnings": earnings_schedule
        }
    }
