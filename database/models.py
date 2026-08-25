"""
Database Models Dataclasses & Enums (Task W10-1)
Universal Data Structures for W-V10 Portfolio Core.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class AccountType(str, Enum):
    EQUITY_BROKER = "EQUITY_BROKER"
    CRYPTO_EXCHANGE = "CRYPTO_EXCHANGE"
    BANK_DEPOSIT = "BANK_DEPOSIT"
    PHYSICAL_ASSET = "PHYSICAL_ASSET"


class AssetClass(str, Enum):
    EQUITY = "EQUITY"
    CRYPTO = "CRYPTO"
    FOREX = "FOREX"
    DEPOSIT = "DEPOSIT"
    COMMODITY = "COMMODITY"
    PROPERTY = "PROPERTY"
    VEHICLE = "VEHICLE"


class TransactionType(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    DIVIDEND = "DIVIDEND"
    INTEREST = "INTEREST"
    DEPOSIT = "DEPOSIT"
    WITHDRAWAL = "WITHDRAWAL"
    FEE = "FEE"
    TAX = "TAX"
    TRANSFER = "TRANSFER"
    SPLIT = "SPLIT"
    BONUS = "BONUS"
    COUPON = "COUPON"
    CORPORATE_ACTION = "CORPORATE_ACTION"


class LiabilityType(str, Enum):
    MORTGAGE = "MORTGAGE"
    VEHICLE_LOAN = "VEHICLE_LOAN"
    TAX = "TAX"
    MAINTENANCE = "MAINTENANCE"
    OTHER = "OTHER"


@dataclass
class AccountRecord:
    id: int
    user_id: int
    account_type: str
    institution_name: str
    account_number: Optional[str] = None
    currency: str = "IDR"
    is_active: bool = True
    last_synced_at: Optional[str] = None
    created_at: Optional[str] = None


@dataclass
class AssetRecord:
    id: int
    symbol: str
    asset_class: str
    name: str
    currency: str = "IDR"
    created_at: Optional[str] = None


@dataclass
class TransactionRecord:
    id: int
    account_id: int
    transaction_type: str
    asset_id: Optional[int] = None
    quantity: float = 0.0
    price: float = 0.0
    amount: float = 0.0
    fee: float = 0.0
    tax: float = 0.0
    currency: str = "IDR"
    transaction_date: Optional[str] = None
    notes: Optional[str] = None
    created_at: Optional[str] = None


@dataclass
class HoldingRecord:
    id: int
    account_id: int
    asset_id: int
    quantity: float = 0.0
    average_cost: float = 0.0
    current_value: float = 0.0
    unrealized_pnl: float = 0.0
    realized_pnl: float = 0.0
    updated_at: Optional[str] = None
    last_valued_at: Optional[str] = None
    custom_annual_growth_rate: Optional[float] = None


@dataclass
class SnapshotRecord:
    id: int
    user_id: int
    account_id: Optional[int]
    total_value: float
    total_cash: float
    total_cost_basis: float
    total_unrealized_pnl: float
    total_realized_pnl: float
    snapshot_at: str


@dataclass
class LiabilityRecord:
    id: int
    holding_id: int
    liability_type: str
    outstanding_balance: float = 0.0
    monthly_payment: float = 0.0
    interest_rate: Optional[float] = None
    due_date: Optional[str] = None
    notes: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

