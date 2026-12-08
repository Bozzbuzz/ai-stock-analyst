import numpy as np
import pandas as pd
import pytest

import web_app


class _NewsDownTicker:
    @property
    def news(self):
        raise Exception("*** YAHOO! FINANCE IS CURRENTLY DOWN! ***")


class _NewsOkTicker:
    news = []


class _NoCache:
    def get_dict(self, key):
        return None

    def set_dict(self, key, value):
        pass


def _price_frame(days=260):
    idx = pd.bdate_range(end="2026-12-07", periods=days)
    close = 9000 + np.cumsum(np.random.default_rng(1).normal(0, 50, days))
    return pd.DataFrame({
        "Open": close, "High": close * 1.01, "Low": close * 0.99,
        "Close": close, "Volume": np.full(days, 20_000_000),
    }, index=idx)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(web_app, "analysis_cache", _NoCache())
    monkeypatch.setattr(web_app, "calculate_market_regime",
                        lambda *a, **k: {"market_regime": "SIDEWAYS", "market_score": 50})
    monkeypatch.setattr(web_app, "fetch_google_news", lambda *a, **k: [])
    import providers
    monkeypatch.setattr(providers.YahooProvider, "get_fundamental_data",
                        lambda self, t: {"trailingPE": 15.0, "priceToBook": 3.0,
                                         "returnOnEquity": 0.2, "trailingEps": 600.0})
    web_app.app.config["TESTING"] = True
    return web_app.app.test_client()


def test_news_outage_still_returns_price_analysis(client, monkeypatch):
    monkeypatch.setattr(web_app.yf, "download", lambda *a, **k: _price_frame())
    monkeypatch.setattr(web_app.yf, "Ticker", lambda t: _NewsDownTicker())

    resp = client.get("/api/analyze?ticker=BBCA")

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["success"] is True
    assert body["news"] == []
    assert body["data_source"]["news_status"] == "unavailable"
    assert "YAHOO" in body["data_source"]["news_error"]
    assert body["data_source"]["price_status"] == "available"
    assert body["data_source"]["price_as_of"] == "2026-12-07"
    assert body["technical"]["price"] > 0


def test_news_available_reports_available(client, monkeypatch):
    monkeypatch.setattr(web_app.yf, "download", lambda *a, **k: _price_frame())
    monkeypatch.setattr(web_app.yf, "Ticker", lambda t: _NewsOkTicker())

    body = client.get("/api/analyze?ticker=BBCA").get_json()

    assert body["data_source"]["news_status"] == "available"
    assert body["data_source"]["news_error"] is None


def test_price_download_failure_returns_503_without_fake_signal(client, monkeypatch):
    def boom(*a, **k):
        raise Exception("HTTP 429 Too Many Requests")
    monkeypatch.setattr(web_app.yf, "download", boom)
    monkeypatch.setattr(web_app.yf, "Ticker", lambda t: _NewsOkTicker())

    resp = client.get("/api/analyze?ticker=BBCA")

    assert resp.status_code == 503
    body = resp.get_json()
    assert body["success"] is False
    assert "recommendation" not in body
    assert body["data_source"]["price_status"] == "unavailable"
    assert "429" in body["data_source"]["price_error"]


def test_empty_price_data_returns_503(client, monkeypatch):
    monkeypatch.setattr(web_app.yf, "download", lambda *a, **k: pd.DataFrame())
    monkeypatch.setattr(web_app.yf, "Ticker", lambda t: _NewsOkTicker())

    resp = client.get("/api/analyze?ticker=BBCA")

    assert resp.status_code == 503
    assert "recommendation" not in resp.get_json()


def test_fundamental_failure_uses_no_fabricated_values(client, monkeypatch):
    import providers

    def fail(self, t):
        raise Exception("HTTP 401 Invalid Crumb")
    monkeypatch.setattr(providers.YahooProvider, "get_fundamental_data", fail)
    monkeypatch.setattr(web_app.yf, "download", lambda *a, **k: _price_frame())
    monkeypatch.setattr(web_app.yf, "Ticker", lambda t: _NewsOkTicker())

    resp = client.get("/api/analyze?ticker=BBCA")

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["data_source"]["fundamental_status"] == "unavailable"
    assert body["fundamental"]["per"] is None
    assert body["fundamental"]["pbv"] is None
    assert body["recommendation"] in ("RESEARCH_ONLY", "AVOID", "HOLD")
