"""
Test suite for W-V28: Market Intelligence Fetch Resilience & Timeout Handling

Tests the following:
1. Retry logic with exponential backoff (1s, 2s, 4s timeouts)
2. Timeout guard prevents hanging requests
3. Data freshness metadata (data_age_seconds, fetch_success flags)
4. Fallback to static baseline on all retries exhausted
5. Transparent fallback for non-ticker commodities (COAL, NICKEL, CPO)
"""

import pytest
import pandas as pd
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock
import time

from modules.market_intelligence import (
    fetch_macro_assets_data,
    _fetch_macro_assets_with_retry,
    MACRO_ASSET_SPECS
)


class TestRetryLogic:
    """Tests for exponential backoff retry mechanism."""

    def test_fetch_succeeds_on_first_attempt(self):
        """Successful fetch on first attempt should not retry."""
        mock_df = pd.DataFrame({
            ('GC=F', 'Close'): [2385.0],
            ('CL=F', 'Close'): [81.4],
            ('USDIDR=X', 'Close'): [16200],
        })
        mock_df.columns = pd.MultiIndex.from_tuples(mock_df.columns)

        tickers = ['GC=F', 'CL=F', 'USDIDR=X']

        with patch('yfinance.download', return_value=mock_df) as mock_yf:
            result_df, timestamp = _fetch_macro_assets_with_retry(tickers, max_retries=3)

            # Should succeed on first attempt
            assert mock_yf.call_count == 1
            assert result_df is not None
            assert timestamp is not None

    def test_fetch_retries_on_timeout(self):
        """Fetch should retry with exponential backoff on timeout."""
        import requests

        mock_df = pd.DataFrame({
            ('GC=F', 'Close'): [2385.0],
            ('CL=F', 'Close'): [81.4],
        })
        mock_df.columns = pd.MultiIndex.from_tuples(mock_df.columns)

        tickers = ['GC=F', 'CL=F']

        # Fail twice, succeed on third
        with patch('yfinance.download') as mock_yf:
            mock_yf.side_effect = [
                requests.exceptions.Timeout(),
                requests.exceptions.Timeout(),
                mock_df
            ]

            result_df, timestamp = _fetch_macro_assets_with_retry(tickers, max_retries=3)

            # Should retry 3 times total
            assert mock_yf.call_count == 3
            assert result_df is not None
            assert timestamp is not None

    def test_fetch_fallback_after_all_retries_exhausted(self):
        """Fetch should return None after all retries exhausted."""
        import requests

        tickers = ['GC=F', 'CL=F']

        with patch('yfinance.download') as mock_yf:
            mock_yf.side_effect = requests.exceptions.Timeout()

            result_df, timestamp = _fetch_macro_assets_with_retry(tickers, max_retries=3)

            # Should attempt 3 times then give up
            assert mock_yf.call_count == 3
            assert result_df is None
            assert timestamp is None

    def test_timeout_values_escalate(self):
        """Timeout values should escalate: 1s, 2s, 4s."""
        import requests

        tickers = ['GC=F']

        with patch('yfinance.download') as mock_yf:
            mock_yf.side_effect = requests.exceptions.Timeout()

            _fetch_macro_assets_with_retry(tickers, max_retries=3)

            # Check timeout parameter for each call
            calls = mock_yf.call_args_list
            assert len(calls) == 3
            assert calls[0][1]['timeout'] == 1
            assert calls[1][1]['timeout'] == 2
            assert calls[2][1]['timeout'] == 4


class TestDataFreshnessMetadata:
    """Tests for data freshness and fetch success flags."""

    def test_live_data_includes_age_and_success_flags(self):
        """Live fetched data should include data_age_seconds and fetch_success=True."""
        mock_df = pd.DataFrame({
            ('GC=F', 'Close'): [2385.0, 2370.0],
            ('CL=F', 'Close'): [81.4, 80.95],
            ('USDIDR=X', 'Close'): [16200, 16195],
        })
        mock_df.columns = pd.MultiIndex.from_tuples(mock_df.columns)

        fetch_timestamp = datetime.now()

        results = fetch_macro_assets_data(macro_df=mock_df, fetch_timestamp=fetch_timestamp)

        # Find results for live tickers
        gold_result = next(r for r in results if r['symbol'] == 'GOLD')
        oil_result = next(r for r in results if r['symbol'] == 'OIL (WTI)')
        usdidr_result = next(r for r in results if r['symbol'] == 'USD/IDR')

        # All should have fetch_success=True and is_live=True
        assert gold_result['fetch_success'] is True
        assert gold_result['is_live'] is True
        assert gold_result['data_age_seconds'] is not None
        assert gold_result['data_age_seconds'] >= 0

        assert oil_result['fetch_success'] is True
        assert oil_result['is_live'] is True

        assert usdidr_result['fetch_success'] is True
        assert usdidr_result['is_live'] is True

    @patch('modules.market_intelligence._fetch_macro_assets_with_retry', return_value=(None, None))
    def test_fallback_data_has_false_flags(self, mock_fetch):
        """Fallback data should have fetch_success=False and is_live=False."""
        results = fetch_macro_assets_data(macro_df=None, fetch_timestamp=None)

        # All results should have is_live=False when no data fetched
        for result in results:
            assert result['fetch_success'] is False
            assert result['is_live'] is False
            assert result['data_age_seconds'] is None

    def test_non_ticker_commodities_marked_correctly(self):
        """Assets without tickers (COAL, NICKEL, CPO) should have is_live=False."""
        results = fetch_macro_assets_data(macro_df=None, fetch_timestamp=None)

        # COAL, NICKEL, CPO don't have tickers
        coal = next(r for r in results if r['symbol'] == 'COAL (NEWC)')
        nickel = next(r for r in results if r['symbol'] == 'NICKEL')
        cpo = next(r for r in results if r['symbol'] == 'CPO')

        for asset in [coal, nickel, cpo]:
            assert asset['is_live'] is False
            assert asset['fetch_success'] is False
            assert asset['data_age_seconds'] is None

    def test_data_age_seconds_accuracy(self):
        """data_age_seconds should accurately reflect time since fetch."""
        mock_df = pd.DataFrame({
            ('GC=F', 'Close'): [2385.0, 2370.0],
        })
        mock_df.columns = pd.MultiIndex.from_tuples(mock_df.columns)

        # Fetch timestamp 5 seconds ago
        fetch_timestamp = datetime.now() - timedelta(seconds=5)

        results = fetch_macro_assets_data(macro_df=mock_df, fetch_timestamp=fetch_timestamp)
        gold = next(r for r in results if r['symbol'] == 'GOLD')

        # data_age_seconds should be approximately 5 (allow 1 second margin)
        assert gold['data_age_seconds'] >= 4
        assert gold['data_age_seconds'] <= 6


class TestSourceLabels:
    """Tests for human-readable source descriptions."""

    def test_live_data_source_label(self):
        """Live fetched data should have source='Yahoo Finance (Live)'."""
        mock_df = pd.DataFrame({
            ('GC=F', 'Close'): [2385.0, 2370.0],
        })
        mock_df.columns = pd.MultiIndex.from_tuples(mock_df.columns)

        fetch_timestamp = datetime.now()
        results = fetch_macro_assets_data(macro_df=mock_df, fetch_timestamp=fetch_timestamp)

        gold = next(r for r in results if r['symbol'] == 'GOLD')
        assert gold['source'] == 'Yahoo Finance (Live)'

    @patch('modules.market_intelligence._fetch_macro_assets_with_retry', return_value=(None, None))
    def test_fallback_data_source_label(self, mock_fetch):
        """Fallback data should have source='Data Acuan (Offline)'."""
        results = fetch_macro_assets_data(macro_df=None, fetch_timestamp=None)

        gold = next(r for r in results if r['symbol'] == 'GOLD')
        assert gold['source'] == 'Data Acuan (Offline)'

    @patch('modules.market_intelligence._fetch_macro_assets_with_retry', return_value=(None, None))
    def test_non_ticker_commodity_source_label(self, mock_fetch):
        """Non-ticker commodities should have source='Acuan Pasar (Estimasi)' or 'Acuan Pasar / Estimasi'."""
        results = fetch_macro_assets_data(macro_df=None, fetch_timestamp=None)

        coal = next(r for r in results if r['symbol'] == 'COAL (NEWC)')
        assert coal['source'] in ['Acuan Pasar (Estimasi)', 'Acuan Pasar / Estimasi']


class TestAllMacroAssets:
    """Tests that all 13 macro assets are rendered with correct metadata."""

    def test_all_13_assets_returned(self):
        """fetch_macro_assets_data should return exactly 13 assets."""
        results = fetch_macro_assets_data(macro_df=None, fetch_timestamp=None)

        assert len(results) == 13

        # Verify all expected symbols present
        expected_symbols = [
            'USD/IDR', 'GOLD', 'OIL (WTI)', 'COAL (NEWC)', 'NICKEL', 'CPO',
            'BTC/USD', 'S&P 500', 'NASDAQ', 'DOW JONES', 'HANG SENG', 'NIKKEI 225', 'SHANGHAI'
        ]

        returned_symbols = {r['symbol'] for r in results}
        assert returned_symbols == set(expected_symbols)

    def test_all_assets_have_required_fields(self):
        """All assets should have required metadata fields."""
        results = fetch_macro_assets_data(macro_df=None, fetch_timestamp=None)

        required_fields = [
            'symbol', 'name', 'value', 'change', 'impact', 'affected',
            'is_live', 'data_age_seconds', 'fetch_success', 'source'
        ]

        for result in results:
            for field in required_fields:
                assert field in result, f"Missing field '{field}' in result for {result.get('symbol')}"


class TestIntegration:
    """Integration tests for complete fetch workflow."""

    def test_fetch_with_partial_data_failure(self):
        """Handle case where some tickers fail but others succeed."""
        # Mock data with missing columns for some tickers
        mock_df = pd.DataFrame({
            ('GC=F', 'Close'): [2385.0, 2370.0],
            ('CL=F', 'Close'): [81.4, 80.95],
        })
        mock_df.columns = pd.MultiIndex.from_tuples(mock_df.columns)

        fetch_timestamp = datetime.now()
        results = fetch_macro_assets_data(macro_df=mock_df, fetch_timestamp=fetch_timestamp)

        # Tickers that were in the data should be live
        gold = next(r for r in results if r['symbol'] == 'GOLD')
        assert gold['is_live'] is True

        # Tickers not in the data should fallback
        btc = next(r for r in results if r['symbol'] == 'BTC/USD')
        assert btc['is_live'] is False

    def test_logging_on_retry_and_fallback(self, caplog):
        """Retry and fallback events should be logged."""
        import requests
        import logging

        caplog.set_level(logging.WARNING)
        tickers = ['GC=F']

        with patch('yfinance.download') as mock_yf:
            mock_yf.side_effect = requests.exceptions.Timeout()

            result_df, timestamp = _fetch_macro_assets_with_retry(tickers, max_retries=2)

            # Check that timeout warnings were logged
            assert any('Timeout' in record.message for record in caplog.records)


class TestMetadataConsistency:
    """Tests for consistency of metadata across responses."""

    def test_is_live_implies_fetch_success(self):
        """When is_live=True, fetch_success should also be True."""
        mock_df = pd.DataFrame({
            ('GC=F', 'Close'): [2385.0, 2370.0],
        })
        mock_df.columns = pd.MultiIndex.from_tuples(mock_df.columns)

        fetch_timestamp = datetime.now()
        results = fetch_macro_assets_data(macro_df=mock_df, fetch_timestamp=fetch_timestamp)

        for result in results:
            if result['is_live']:
                assert result['fetch_success'] is True

    def test_fetch_success_false_implies_is_live_false(self):
        """When fetch_success=False, is_live should also be False."""
        results = fetch_macro_assets_data(macro_df=None, fetch_timestamp=None)

        for result in results:
            if not result['fetch_success']:
                assert result['is_live'] is False

    def test_data_age_none_when_not_live(self):
        """When is_live=False, data_age_seconds should be None."""
        results = fetch_macro_assets_data(macro_df=None, fetch_timestamp=None)

        for result in results:
            if not result['is_live']:
                assert result['data_age_seconds'] is None


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
