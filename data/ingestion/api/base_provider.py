"""
Base API Ingestion Provider Interface (Task W11-5)
Abstract base class for future direct broker/bank/exchange connectivity.
Strictly decoupled from live external execution until security, legal, and privacy clearance is complete.
File: data/ingestion/api/base_provider.py
"""

import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from datetime import datetime
from modules.portfolio_core.asset import get_or_create_asset
from modules.portfolio_core.account import update_account_sync
from modules.transactions.engine import process_transaction

logger = logging.getLogger("data.ingestion.api.base_provider")


class BaseAPIProvider(ABC):
    """
    Abstract interface for automated account & transaction sync.
    Concrete providers implement specific broker authentication and protocols.
    """

    def __init__(self, provider_name: str):
        self.provider_name = provider_name
        self.is_connected = False

    @abstractmethod
    def connect(self, credentials: Dict[str, Any]) -> bool:
        """Authenticates with the external financial institution API."""
        pass

    @abstractmethod
    def fetch_accounts(self) -> List[Dict[str, Any]]:
        """Retrieves list of accounts accessible under authenticated credentials."""
        pass

    @abstractmethod
    def fetch_balances(self, account_identifier: str) -> Dict[str, Any]:
        """Retrieves real-time cash and asset balances."""
        pass

    @abstractmethod
    def fetch_transactions(
        self,
        account_identifier: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Retrieves historical trade and cash movement logs."""
        pass

    def sync_to_account(
        self,
        local_account_id: int,
        account_identifier: str,
        start_date: Optional[str] = None,
        db_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Standard sync workflow: Fetches raw remote transactions, resolves assets,
        and routes them through the core Transaction Engine.
        """
        if not self.is_connected:
            raise ConnectionError(f"Provider {self.provider_name} is not connected.")

        remote_txs = self.fetch_transactions(account_identifier, start_date=start_date)
        synced_count = 0
        failed_count = 0
        results = []

        for rtx in remote_txs:
            tx_payload = rtx.copy()
            tx_payload["account_id"] = local_account_id

            symbol = tx_payload.pop("symbol", None)
            if symbol:
                asset = get_or_create_asset(symbol, asset_class="EQUITY", db_path=db_path)
                tx_payload["asset_id"] = asset["id"]

            try:
                res = process_transaction(tx_payload, db_path=db_path)
                results.append({
                    "remote_id": rtx.get("remote_id"),
                    "status": "SUCCESS",
                    "local_id": res["transaction"]["id"] if "transaction" in res else None
                })
                synced_count += 1
            except Exception as e:
                logger.error(f"Error syncing remote transaction {rtx.get('remote_id')}: {e}")
                results.append({
                    "remote_id": rtx.get("remote_id"),
                    "status": "FAILED",
                    "error": str(e)
                })
                failed_count += 1

        update_account_sync(local_account_id, last_synced_at=datetime.now().isoformat(), db_path=db_path)

        return {
            "status": "COMPLETED",
            "provider": self.provider_name,
            "account_id": local_account_id,
            "total_fetched": len(remote_txs),
            "synced_count": synced_count,
            "failed_count": failed_count,
            "results": results
        }
