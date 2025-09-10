-- IBKR Data Storage Schema
-- This script creates the database schema for storing real-time and historical market data

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_stat_statements";

-- Create schemas for organizing data
CREATE SCHEMA IF NOT EXISTS market_data;
CREATE SCHEMA IF NOT EXISTS strategies;
CREATE SCHEMA IF NOT EXISTS system;

-- Set search path
SET search_path TO market_data, public;

-- =====================================================
-- REFERENCE TABLES
-- =====================================================

-- Symbols/Instruments table
CREATE TABLE IF NOT EXISTS symbols (
    symbol_id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    exchange VARCHAR(20) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    primary_exchange VARCHAR(20),
    security_type VARCHAR(10) DEFAULT 'STK',
    description TEXT,
    sector VARCHAR(50),
    industry VARCHAR(100),
    market_cap BIGINT,
    active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    
    CONSTRAINT unique_symbol_exchange UNIQUE (symbol, exchange, currency)
);

-- Create index for fast symbol lookups
CREATE INDEX IF NOT EXISTS idx_symbols_symbol ON symbols (symbol);
CREATE INDEX IF NOT EXISTS idx_symbols_active ON symbols (active) WHERE active = TRUE;

-- =====================================================
-- REAL-TIME DATA TABLES
-- =====================================================

-- Real-time tick data (Level 1 market data)
CREATE TABLE IF NOT EXISTS real_time_ticks (
    tick_id BIGSERIAL PRIMARY KEY,
    symbol_id INTEGER NOT NULL REFERENCES symbols(symbol_id),
    timestamp_utc TIMESTAMPTZ NOT NULL,
    tick_type VARCHAR(20) NOT NULL, -- 'LAST', 'BID', 'ASK', 'VOLUME', etc.
    price DECIMAL(12,4),
    size INTEGER,
    exchange VARCHAR(10),
    conditions TEXT, -- Special conditions or flags
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Partitioning by date for performance
CREATE INDEX IF NOT EXISTS idx_real_time_ticks_symbol_time ON real_time_ticks (symbol_id, timestamp_utc DESC);
CREATE INDEX IF NOT EXISTS idx_real_time_ticks_timestamp ON real_time_ticks (timestamp_utc DESC);
CREATE INDEX IF NOT EXISTS idx_real_time_ticks_tick_type ON real_time_ticks (tick_type);

-- Real-time quotes (best bid/offer)
CREATE TABLE IF NOT EXISTS real_time_quotes (
    quote_id BIGSERIAL PRIMARY KEY,
    symbol_id INTEGER NOT NULL REFERENCES symbols(symbol_id),
    timestamp_utc TIMESTAMPTZ NOT NULL,
    bid_price DECIMAL(12,4),
    bid_size INTEGER,
    ask_price DECIMAL(12,4),
    ask_size INTEGER,
    last_price DECIMAL(12,4),
    last_size INTEGER,
    volume BIGINT,
    high DECIMAL(12,4),
    low DECIMAL(12,4),
    close DECIMAL(12,4),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_real_time_quotes_symbol_time ON real_time_quotes (symbol_id, timestamp_utc DESC);
CREATE INDEX IF NOT EXISTS idx_real_time_quotes_timestamp ON real_time_quotes (timestamp_utc DESC);

-- =====================================================
-- HISTORICAL DATA TABLES
-- =====================================================

-- Historical bars (OHLCV data)
CREATE TABLE IF NOT EXISTS historical_bars (
    bar_id BIGSERIAL PRIMARY KEY,
    symbol_id INTEGER NOT NULL REFERENCES symbols(symbol_id),
    timestamp_utc TIMESTAMPTZ NOT NULL,
    bar_size VARCHAR(20) NOT NULL, -- '1 min', '5 mins', '1 hour', '1 day', etc.
    open_price DECIMAL(12,4) NOT NULL,
    high_price DECIMAL(12,4) NOT NULL,
    low_price DECIMAL(12,4) NOT NULL,
    close_price DECIMAL(12,4) NOT NULL,
    volume BIGINT NOT NULL DEFAULT 0,
    wap DECIMAL(12,4), -- Weighted Average Price
    trade_count INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    
    CONSTRAINT unique_symbol_timestamp_barsize UNIQUE (symbol_id, timestamp_utc, bar_size)
);

-- Indexes for efficient querying
CREATE INDEX IF NOT EXISTS idx_historical_bars_symbol_time ON historical_bars (symbol_id, timestamp_utc DESC);
CREATE INDEX IF NOT EXISTS idx_historical_bars_symbol_barsize_time ON historical_bars (symbol_id, bar_size, timestamp_utc DESC);
CREATE INDEX IF NOT EXISTS idx_historical_bars_timestamp ON historical_bars (timestamp_utc DESC);
CREATE INDEX IF NOT EXISTS idx_historical_bars_barsize ON historical_bars (bar_size);

-- Daily aggregated data for quick access
CREATE TABLE IF NOT EXISTS daily_bars (
    daily_bar_id SERIAL PRIMARY KEY,
    symbol_id INTEGER NOT NULL REFERENCES symbols(symbol_id),
    trade_date DATE NOT NULL,
    open_price DECIMAL(12,4) NOT NULL,
    high_price DECIMAL(12,4) NOT NULL,
    low_price DECIMAL(12,4) NOT NULL,
    close_price DECIMAL(12,4) NOT NULL,
    volume BIGINT NOT NULL DEFAULT 0,
    wap DECIMAL(12,4),
    trade_count INTEGER DEFAULT 0,
    adj_close DECIMAL(12,4), -- Adjusted close for splits/dividends
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    
    CONSTRAINT unique_symbol_date UNIQUE (symbol_id, trade_date)
);

CREATE INDEX IF NOT EXISTS idx_daily_bars_symbol_date ON daily_bars (symbol_id, trade_date DESC);
CREATE INDEX IF NOT EXISTS idx_daily_bars_date ON daily_bars (trade_date DESC);

-- =====================================================
-- STRATEGY SCHEMA TABLES
-- =====================================================

-- Switch to strategies schema
SET search_path TO strategies, public;

-- Strategy definitions
CREATE TABLE IF NOT EXISTS strategy_definitions (
    strategy_id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT,
    version VARCHAR(20) DEFAULT '1.0',
    parameters JSONB, -- Strategy parameters as JSON
    active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Strategy backtests
CREATE TABLE IF NOT EXISTS strategy_backtests (
    backtest_id SERIAL PRIMARY KEY,
    strategy_id INTEGER NOT NULL REFERENCES strategy_definitions(strategy_id),
    name VARCHAR(100) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    initial_capital DECIMAL(15,2) NOT NULL,
    final_capital DECIMAL(15,2),
    total_return DECIMAL(8,4),
    max_drawdown DECIMAL(8,4),
    sharpe_ratio DECIMAL(8,4),
    win_rate DECIMAL(8,4),
    total_trades INTEGER,
    parameters JSONB, -- Backtest-specific parameters
    results JSONB, -- Detailed backtest results
    status VARCHAR(20) DEFAULT 'PENDING', -- PENDING, RUNNING, COMPLETED, FAILED
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ
);

-- Strategy trades (for backtesting and live trading)
CREATE TABLE IF NOT EXISTS strategy_trades (
    trade_id BIGSERIAL PRIMARY KEY,
    strategy_id INTEGER NOT NULL REFERENCES strategy_definitions(strategy_id),
    backtest_id INTEGER REFERENCES strategy_backtests(backtest_id),
    symbol_id INTEGER NOT NULL REFERENCES market_data.symbols(symbol_id),
    trade_type VARCHAR(10) NOT NULL, -- 'BUY', 'SELL'
    quantity INTEGER NOT NULL,
    entry_price DECIMAL(12,4) NOT NULL,
    entry_time TIMESTAMPTZ NOT NULL,
    exit_price DECIMAL(12,4),
    exit_time TIMESTAMPTZ,
    pnl DECIMAL(12,4),
    pnl_pct DECIMAL(8,4),
    commission DECIMAL(8,4) DEFAULT 0,
    status VARCHAR(20) DEFAULT 'OPEN', -- OPEN, CLOSED, CANCELLED
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_strategy_trades_strategy_time ON strategy_trades (strategy_id, entry_time DESC);
CREATE INDEX IF NOT EXISTS idx_strategy_trades_backtest ON strategy_trades (backtest_id);
CREATE INDEX IF NOT EXISTS idx_strategy_trades_symbol ON strategy_trades (symbol_id);

-- =====================================================
-- SYSTEM SCHEMA TABLES
-- =====================================================

-- Switch to system schema
SET search_path TO system, public;

-- Data ingestion log
CREATE TABLE IF NOT EXISTS data_ingestion_log (
    log_id BIGSERIAL PRIMARY KEY,
    data_type VARCHAR(50) NOT NULL, -- 'real_time_ticks', 'historical_bars', etc.
    symbol VARCHAR(20),
    start_time TIMESTAMPTZ,
    end_time TIMESTAMPTZ,
    records_processed INTEGER DEFAULT 0,
    records_inserted INTEGER DEFAULT 0,
    records_updated INTEGER DEFAULT 0,
    records_failed INTEGER DEFAULT 0,
    status VARCHAR(20) DEFAULT 'STARTED', -- STARTED, COMPLETED, FAILED
    error_message TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_data_ingestion_log_type_time ON data_ingestion_log (data_type, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_data_ingestion_log_status ON data_ingestion_log (status);

-- System configuration
CREATE TABLE IF NOT EXISTS system_config (
    config_id SERIAL PRIMARY KEY,
    key VARCHAR(100) NOT NULL UNIQUE,
    value TEXT,
    description TEXT,
    config_type VARCHAR(20) DEFAULT 'STRING', -- STRING, INTEGER, BOOLEAN, JSON
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Insert default configuration values
INSERT INTO system_config (key, value, description, config_type) VALUES
('data_retention_days', '365', 'Number of days to retain real-time tick data', 'INTEGER'),
('max_symbols_per_request', '100', 'Maximum symbols to request in a single API call', 'INTEGER'),
('enable_real_time_data', 'true', 'Enable real-time data collection', 'BOOLEAN'),
('enable_historical_data', 'true', 'Enable historical data collection', 'BOOLEAN'),
('default_bar_sizes', '["1 min", "5 mins", "15 mins", "1 hour", "1 day"]', 'Default bar sizes to collect', 'JSON')
ON CONFLICT (key) DO NOTHING;

-- =====================================================
-- VIEWS FOR CONVENIENCE
-- =====================================================

-- Reset search path to include all schemas
SET search_path TO market_data, strategies, system, public;

-- View for latest quotes per symbol
CREATE OR REPLACE VIEW latest_quotes AS
SELECT DISTINCT ON (s.symbol)
    s.symbol,
    s.exchange,
    s.currency,
    q.timestamp_utc,
    q.bid_price,
    q.bid_size,
    q.ask_price,
    q.ask_size,
    q.last_price,
    q.last_size,
    q.volume,
    q.high,
    q.low,
    q.close
FROM market_data.symbols s
JOIN market_data.real_time_quotes q ON s.symbol_id = q.symbol_id
WHERE s.active = TRUE
ORDER BY s.symbol, q.timestamp_utc DESC;

-- View for daily performance summary
CREATE OR REPLACE VIEW daily_performance AS
SELECT 
    s.symbol,
    s.exchange,
    d.trade_date,
    d.open_price,
    d.high_price,
    d.low_price,
    d.close_price,
    d.volume,
    ROUND(((d.close_price - d.open_price) / d.open_price * 100)::numeric, 2) as daily_change_pct,
    d.wap,
    d.trade_count
FROM market_data.symbols s
JOIN market_data.daily_bars d ON s.symbol_id = d.symbol_id
WHERE s.active = TRUE
ORDER BY d.trade_date DESC, s.symbol;

-- =====================================================
-- FUNCTIONS AND TRIGGERS
-- =====================================================

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Apply update triggers to relevant tables
CREATE TRIGGER update_symbols_updated_at BEFORE UPDATE ON market_data.symbols
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_historical_bars_updated_at BEFORE UPDATE ON market_data.historical_bars
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_daily_bars_updated_at BEFORE UPDATE ON market_data.daily_bars
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_strategy_definitions_updated_at BEFORE UPDATE ON strategies.strategy_definitions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_system_config_updated_at BEFORE UPDATE ON system.system_config
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Function to clean up old real-time data
CREATE OR REPLACE FUNCTION cleanup_old_realtime_data()
RETURNS INTEGER AS $$
DECLARE
    retention_days INTEGER;
    deleted_count INTEGER;
    tick_deleted INTEGER;
    quote_deleted INTEGER;
BEGIN
    -- Get retention period from config
    SELECT value::INTEGER INTO retention_days 
    FROM system.system_config 
    WHERE key = 'data_retention_days';
    
    IF retention_days IS NULL THEN
        retention_days := 365; -- Default fallback
    END IF;
    
    -- Delete old tick data
    DELETE FROM market_data.real_time_ticks 
    WHERE timestamp_utc < CURRENT_TIMESTAMP - INTERVAL '1 day' * retention_days;
    
    GET DIAGNOSTICS tick_deleted = ROW_COUNT;
    
    -- Delete old quote data
    DELETE FROM market_data.real_time_quotes 
    WHERE timestamp_utc < CURRENT_TIMESTAMP - INTERVAL '1 day' * retention_days;
    
    GET DIAGNOSTICS quote_deleted = ROW_COUNT;
    
    deleted_count := tick_deleted + quote_deleted;
    
    RETURN deleted_count;
END;
$$ LANGUAGE plpgsql;

-- Grant permissions to ibkr_user
GRANT USAGE ON SCHEMA market_data TO ibkr_user;
GRANT USAGE ON SCHEMA strategies TO ibkr_user;
GRANT USAGE ON SCHEMA system TO ibkr_user;

GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA market_data TO ibkr_user;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA strategies TO ibkr_user;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA system TO ibkr_user;

GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA market_data TO ibkr_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA strategies TO ibkr_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA system TO ibkr_user;

-- Set default search path for ibkr_user
ALTER USER ibkr_user SET search_path TO market_data, strategies, system, public;

-- Success message
DO $$
BEGIN
    RAISE NOTICE 'IBKR database schema created successfully!';
    RAISE NOTICE 'Schemas: market_data, strategies, system';
    RAISE NOTICE 'Key tables: symbols, real_time_ticks, real_time_quotes, historical_bars, daily_bars';
    RAISE NOTICE 'User ibkr_user granted full access to all schemas';
END $$;
