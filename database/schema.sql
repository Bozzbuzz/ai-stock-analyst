-- Schema SQLite untuk Portfolio Core (Wealth Platform W-V10)

CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    account_type TEXT NOT NULL, -- EQUITY_BROKER, CRYPTO_EXCHANGE, BANK_DEPOSIT, PHYSICAL_ASSET
    institution_name TEXT NOT NULL,
    account_number TEXT,
    currency TEXT DEFAULT 'IDR',
    is_active INTEGER DEFAULT 1,
    last_synced_at TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS assets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT UNIQUE NOT NULL, -- Misal: BBRI.JK, BTC-USD, GOLD
    asset_class TEXT NOT NULL, -- EQUITY, CRYPTO, FOREX, DEPOSIT, COMMODITY, PROPERTY, VEHICLE
    name TEXT NOT NULL,
    currency TEXT DEFAULT 'IDR',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS asset_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id INTEGER NOT NULL,
    price REAL NOT NULL,
    timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
    source TEXT DEFAULT 'yfinance',
    FOREIGN KEY (asset_id) REFERENCES assets(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL,
    asset_id INTEGER, -- Nullable untuk cash-only transactions (DEPOSIT/WITHDRAWAL)
    transaction_type TEXT NOT NULL, -- BUY, SELL, DIVIDEND, INTEREST, DEPOSIT, WITHDRAWAL, FEE, TAX, TRANSFER, SPLIT, BONUS, CORPORATE_ACTION
    quantity REAL DEFAULT 0,
    price REAL DEFAULT 0,
    amount REAL DEFAULT 0,
    fee REAL DEFAULT 0,
    tax REAL DEFAULT 0,
    currency TEXT DEFAULT 'IDR',
    transaction_date TEXT DEFAULT CURRENT_TIMESTAMP,
    notes TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE CASCADE,
    FOREIGN KEY (asset_id) REFERENCES assets(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS holdings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL,
    asset_id INTEGER NOT NULL,
    quantity REAL DEFAULT 0,
    average_cost REAL DEFAULT 0,
    current_value REAL DEFAULT 0,
    unrealized_pnl REAL DEFAULT 0,
    realized_pnl REAL DEFAULT 0,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    last_valued_at TEXT, -- W-V18: timestamp valuasi manual terakhir (aset tidak bergerak: properti/kendaraan/logam mulia)
    custom_annual_growth_rate REAL, -- W-V20: custom annual growth/depreciation rate override for future value projection
    FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE CASCADE,
    FOREIGN KEY (asset_id) REFERENCES assets(id) ON DELETE CASCADE,
    UNIQUE(account_id, asset_id)
);

CREATE TABLE IF NOT EXISTS cash_balances (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL UNIQUE,
    balance REAL DEFAULT 0,
    currency TEXT DEFAULT 'IDR',
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS portfolio_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    account_id INTEGER, -- Nullable untuk snapshot agregat total user
    total_value REAL DEFAULT 0,
    total_cash REAL DEFAULT 0,
    total_cost_basis REAL DEFAULT 0,
    total_unrealized_pnl REAL DEFAULT 0,
    total_realized_pnl REAL DEFAULT 0,
    snapshot_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS target_allocations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER UNIQUE NOT NULL,
    equity_pct REAL DEFAULT 40.0,
    forex_pct REAL DEFAULT 15.0,
    crypto_pct REAL DEFAULT 5.0,
    deposit_pct REAL DEFAULT 25.0,
    cash_pct REAL DEFAULT 15.0,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS macro_indicators (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    indicator_code TEXT NOT NULL,
    indicator_name TEXT NOT NULL,
    value REAL NOT NULL,
    unit TEXT NOT NULL,
    effective_date TEXT NOT NULL,
    source TEXT NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS liabilities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    holding_id INTEGER NOT NULL,
    liability_type TEXT NOT NULL, -- MORTGAGE, VEHICLE_LOAN, TAX, MAINTENANCE, OTHER
    outstanding_balance REAL NOT NULL DEFAULT 0,
    monthly_payment REAL DEFAULT 0,
    interest_rate REAL,
    due_date TEXT,
    notes TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (holding_id) REFERENCES holdings(id) ON DELETE CASCADE
);

-- W-V29: Immutable audit trail for compliance & debugging
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
    action_type TEXT NOT NULL, -- BUY, SELL, EDIT_VALUATION, ADD_LIABILITY, UPDATE_LIABILITY, DELETE_LIABILITY, SET_GROWTH_RATE, RESET_GROWTH_RATE, etc.
    entity_type TEXT NOT NULL, -- holding, liability, account, portfolio_settings
    entity_id INTEGER, -- holding_id, liability_id, account_id, or NULL for portfolio-level actions
    field_changes TEXT, -- JSON {"field_name": {"old": value, "new": value}, ...}
    source TEXT NOT NULL, -- API endpoint path (e.g., "/api/portfolio/v10/transactions/add") or UI component (e.g., "UI:portfolio-edit-modal")
    ip_address TEXT, -- Client IP address
    user_agent TEXT, -- Browser/client user agent string
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- W-V31: Market Benchmarks Foundation (IHSG, S&P 500, Gold, USD/IDR, Bonds)
CREATE TABLE IF NOT EXISTS benchmarks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    name TEXT NOT NULL,
    asset_class TEXT NOT NULL,
    date TEXT NOT NULL,
    price REAL NOT NULL,
    return_pct REAL DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(symbol, date)
);
CREATE INDEX IF NOT EXISTS idx_benchmarks_symbol_date ON benchmarks(symbol, date);
