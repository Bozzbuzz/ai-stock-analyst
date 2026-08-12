import time
import logging
import pandas as pd
import yfinance as yf
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Dict, Any, List

import config
from cache import LocalCache

# Setup logger for providers
logger = logging.getLogger("scanner.providers")

# =====================================================================
# DATACLASSES
# =====================================================================

@dataclass
class TechnicalResult:
    price: float
    ema20: Optional[float]
    ema50: Optional[float]
    ema200: Optional[float]
    rsi: Optional[float]
    macd: Optional[float]
    macd_signal: Optional[float]
    macd_hist: Optional[float]
    volume: int
    volume_ma20: Optional[float]
    technical_score: int
    trend: str
    recent_return_30d: float = 0.0
    ema_score: int = 0
    rsi_score: int = 0
    macd_score: int = 0
    volume_score: int = 0

@dataclass
class FundamentalResult:
    per: Optional[float]
    pbv: Optional[float]
    roe: Optional[float]
    debt: Optional[float]
    dividend_pct: Optional[float]
    per_score: int
    pbv_score: int
    roe_score: int
    debt_score: int
    dividend_score: int
    value_score: int
    max_score: int
    industry: str = ""
    growth_score: float = 50.0
    growth_rate: Optional[float] = None
    data_completeness: float = 1.0

@dataclass
class RiskResult:
    support_1: float
    support_2: float
    resistance_1: float
    resistance_2: float
    buy_low: float
    buy_high: float
    stop_loss: float
    tp1: float
    tp2: float
    risk: float
    reward: float
    rr_ratio: float
    risk_score: int

@dataclass
class FairValueResult:
    eps: Optional[float]
    book_value: Optional[float]
    graham_value: Optional[float]
    pe_fair_value: Optional[float]
    intrinsic_value: Optional[float]
    margin_of_safety: Optional[float]
    valuation_status: str
    valuation_bonus: float
    fair_value_score: int = 50

@dataclass
class ScoreResult:
    base_score: int
    valuation_bonus: float
    final_score: int
    confidence: str
    capped_by_circuit_breaker: bool = False


# =====================================================================
# DATA PROVIDER ABSTRACTION
# =====================================================================

class MarketDataProvider(ABC):
    @abstractmethod
    def download_batch_market_data(self, tickers: List[str]) -> Dict[str, pd.DataFrame]:
        pass

    @abstractmethod
    def get_fundamental_data(self, ticker: str) -> Dict[str, Any]:
        pass

class YahooProvider(MarketDataProvider):
    def __init__(self, cache: Optional[LocalCache] = None):
        self.cache = cache or LocalCache()

    def _retry_request(self, func, *args, **kwargs):
        retries = config.RETRY_COUNT
        backoff = config.BACKOFF_SECONDS
        for attempt in range(retries + 1):
            try:
                # Wrap with timeout if supported, else just run
                return func(*args, **kwargs)
            except Exception as e:
                if attempt == retries:
                    logger.error(f"Request failed after {retries} retries: {str(e)}")
                    raise e
                sleep_time = backoff * (2 ** attempt)
                logger.warning(f"Error occurred: {str(e)}. Retrying in {sleep_time}s (Attempt {attempt + 1}/{retries})...")
                time.sleep(sleep_time)

    def download_batch_market_data(self, tickers: List[str]) -> Dict[str, pd.DataFrame]:
        logger.info(f"Initiating batch download for {len(tickers)} tickers via Yahoo Finance...")
        
        # yf.download can be wrapped in retry logic
        def download_action():
            return yf.download(
                tickers=tickers,
                period=config.SCAN_PERIOD,
                auto_adjust=True,
                group_by="ticker",
                progress=False,
                timeout=config.DOWNLOAD_TIMEOUT
            )
            
        try:
            batch_data = self._retry_request(download_action)
        except Exception as e:
            logger.critical(f"Failed to batch download market data: {str(e)}")
            return {}

        results = {}
        for ticker in tickers:
            ticker_upper = ticker.upper()
            
            # If MultiIndex columns (group_by="ticker")
            if isinstance(batch_data.columns, pd.MultiIndex):
                # Retrieve the dataframe slice for this ticker
                try:
                    df = batch_data[ticker_upper]
                    # Drop rows where all elements are NaN to check if data exists
                    if not df.dropna(how='all').empty:
                        # Clean columns if multiindex level still exists
                        if isinstance(df.columns, pd.MultiIndex):
                            df.columns = df.columns.get_level_values(0)
                        results[ticker_upper] = df
                        # Store in cache
                        self.cache.set_dataframe(ticker_upper, df)
                except KeyError:
                    logger.warning(f"Ticker {ticker_upper} not found in batch download.")
            else:
                # Single ticker downloaded or flat columns
                if len(tickers) == 1:
                    df = batch_data
                    if not df.dropna(how='all').empty:
                        results[ticker_upper] = df
                        self.cache.set_dataframe(ticker_upper, df)
                else:
                    logger.warning("Batch download returned flat columns instead of MultiIndex.")

        return results

    def get_fundamental_data(self, ticker: str) -> Dict[str, Any]:
        ticker_upper = ticker.upper()
        
        # 1. Try reading from local cache
        cached_info = self.cache.get_dict(ticker_upper)
        if cached_info:
            logger.info(f"Loaded cached fundamental info for {ticker_upper}")
            return cached_info

        # 2. If not cached, fetch via yfinance
        logger.info(f"Fetching fundamental info for {ticker_upper} from Yahoo Finance...")
        stock = yf.Ticker(ticker_upper)
        
        info = {}
        
        # Try getting info with retry
        try:
            raw_info = self._retry_request(lambda: stock.info)
            if raw_info:
                info.update(raw_info)
        except Exception as e:
            logger.warning(f"Could not retrieve stock.info for {ticker_upper}: {str(e)}. Attempting fallbacks...")

        # Fallback to fast_info and financial statements if stock.info failed/returned incomplete data
        try:
            fast_info = stock.fast_info
            for key in ["last_price", "market_cap"]:
                if key not in info and hasattr(fast_info, key):
                    info[key] = getattr(fast_info, key)
        except Exception as e:
            logger.debug(f"Fast_info fallback failed for {ticker_upper}: {str(e)}")

        # Map epsTrailingTwelveMonths if trailingEps is missing
        if info.get("trailingEps") is None and info.get("epsTrailingTwelveMonths") is not None:
            info["trailingEps"] = info["epsTrailingTwelveMonths"]

        # Try mapping key metrics using financials / balance sheet if still missing
        missing_keys = ["trailingPE", "priceToBook", "returnOnEquity", "debtToEquity", "dividendYield", "trailingEps", "bookValue"]
        if any(k not in info or info[k] is None for k in missing_keys):
            try:
                # Get financials
                financials = self._retry_request(lambda: stock.financials)
                balance_sheet = self._retry_request(lambda: stock.balance_sheet)
                
                # Extract trailing EPS if missing
                if "trailingEps" not in info or info["trailingEps"] is None:
                    if not financials.empty and "Net Income" in financials.index:
                        # Simple fallback: Net Income / Share Count or trailing net income values
                        info["trailingEps"] = financials.loc["Net Income"].iloc[0] / (info.get("sharesOutstanding") or 1)
                        
                # Extract Book Value if missing
                if "bookValue" not in info or info["bookValue"] is None:
                    if not balance_sheet.empty and "Stockholders Equity" in balance_sheet.index:
                        info["bookValue"] = balance_sheet.loc["Stockholders Equity"].iloc[0] / (info.get("sharesOutstanding") or 1)
            except Exception as e:
                logger.debug(f"Financial statements fallback failed for {ticker_upper}: {str(e)}")

        # Normalization and currency check for Indonesian stocks
        if info:
            currency = info.get("currency")
            price = info.get("currentPrice") or info.get("lastPrice") or info.get("regularMarketPrice") or info.get("last_price")
            book_value = info.get("bookValue")
            eps = info.get("trailingEps")
            
            if ticker_upper.endswith(".JK") and price and price > 100:
                # Fetch USD/IDR exchange rate if needed
                usd_idr_rate = None
                
                # 1. Book Value currency mismatch check (USD to IDR)
                if book_value and book_value < (price * 0.005):
                    logger.warning(f"Detected potential Book Value currency mismatch for {ticker_upper} (Book Value: {book_value} vs Price: {price}). Normalizing USD to IDR...")
                    if usd_idr_rate is None:
                        usd_idr_rate = 15500.0
                        try:
                            rate_stock = yf.Ticker("USDIDR=X")
                            rate_info = rate_stock.fast_info
                            if hasattr(rate_info, "last_price") and rate_info.last_price > 10000:
                                usd_idr_rate = float(rate_info.last_price)
                        except Exception as ex:
                            logger.debug(f"Failed to fetch real-time USD/IDR exchange rate, using static fallback: {str(ex)}")

                    corrected_bv = round(book_value * usd_idr_rate, 2)
                    info["bookValue"] = corrected_bv
                    info["priceToBook"] = round(price / corrected_bv, 2)
                    info["data_quality_warning"] = f"Book Value otomatis dikoreksi USD ke IDR dengan kurs 1:{int(usd_idr_rate)}"
                    logger.info(f"Book Value normalized for {ticker_upper}: new BVPS = Rp {corrected_bv}, new PBV = {info['priceToBook']}x")

                # 2. EPS currency mismatch check (USD to IDR)
                if eps and eps > 0 and eps < (price * 0.001):
                    logger.warning(f"Detected potential EPS currency mismatch for {ticker_upper} (EPS: {eps} vs Price: {price}). Normalizing USD to IDR...")
                    if usd_idr_rate is None:
                        usd_idr_rate = 15500.0
                        try:
                            rate_stock = yf.Ticker("USDIDR=X")
                            rate_info = rate_stock.fast_info
                            if hasattr(rate_info, "last_price") and rate_info.last_price > 10000:
                                usd_idr_rate = float(rate_info.last_price)
                        except Exception as ex:
                            logger.debug(f"Failed to fetch real-time USD/IDR exchange rate, using static fallback: {str(ex)}")

                    corrected_eps = round(eps * usd_idr_rate, 2)
                    info["trailingEps"] = corrected_eps
                    logger.info(f"EPS normalized for {ticker_upper}: new EPS = Rp {corrected_eps}")

        # Cache the resulting info dict if it contains at least some metrics
        if info:
            self.cache.set_dict(ticker_upper, info)
            
        return info

