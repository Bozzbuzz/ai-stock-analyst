"""
Mock Broker API Provider (Task W11-5)
Demonstrates the API ingestion framework in sandbox mode.
IMPORTANT: Live broker/exchange execution is deliberately inactive until formal compliance sign-off.
File: data/ingestion/api/mock_provider.py
"""

from typing import Dict, Any, List, Optional
from data.ingestion.api.base_provider import BaseAPIProvider


class MockBrokerProvider(BaseAPIProvider):
    """
    Mock broker provider implementing BaseAPIProvider for automated test validation.
    """

    def __init__(self):
        super().__init__(provider_name="MockSekuritasAPI")
        self.mock_trades: List[Dict[str, Any]] = [
            {
                "remote_id": "MOCK-TX-001",
                "transaction_type": "DEPOSIT",
                "amount": 25_000_000.0,
                "fee": 0.0,
                "transaction_date": "2026-08-01 09:00:00",
                "notes": "Mock API Initial Deposit"
            },
            {
                "remote_id": "MOCK-TX-002",
                "transaction_type": "BUY",
                "symbol": "BMRI.JK",
                "quantity": 1000.0,
                "price": 6500.0,
                "amount": 6_500_000.0,
                "fee": 15_000.0,
                "transaction_date": "2026-08-02 10:15:00",
                "notes": "Mock API Trade BUY BMRI"
            },
            {
                "remote_id": "MOCK-TX-003",
                "transaction_type": "DIVIDEND",
                "symbol": "BMRI.JK",
                "amount": 150_000.0,
                "tax": 15_000.0,
                "transaction_date": "2026-08-10 14:00:00",
                "notes": "Mock API Cash Dividend"
            }
        ]

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """Validates mock API key."""
        api_key = credentials.get("api_key")
        if api_key and len(api_key) >= 8:
            self.is_connected = True
            return True
        return False

    def fetch_accounts(self) -> List[Dict[str, Any]]:
        if not self.is_connected:
            raise ConnectionError("Provider not connected.")
        return [
            {
                "account_identifier": "ACC-MOCK-8888",
                "account_name": "Mock Mandiri Sekuritas Regular",
                "currency": "IDR",
                "type": "EQUITY_BROKER"
            }
        ]

    def fetch_balances(self, account_identifier: str) -> Dict[str, Any]:
        if not self.is_connected:
            raise ConnectionError("Provider not connected.")
        return {
            "account_identifier": account_identifier,
            "cash_balance": 18_635_000.0,
            "currency": "IDR"
        }

    def fetch_transactions(
        self,
        account_identifier: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        if not self.is_connected:
            raise ConnectionError("Provider not connected.")
        return self.mock_trades
