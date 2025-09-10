-- Sample data for IBKR database
-- This script inserts sample symbols and configuration for testing

-- Set search path
SET search_path TO market_data, strategies, system, public;

-- Insert sample symbols
INSERT INTO market_data.symbols (symbol, exchange, currency, primary_exchange, security_type, description, sector, industry) VALUES
-- Major US Stocks
('AAPL', 'SMART', 'USD', 'NASDAQ', 'STK', 'Apple Inc.', 'Technology', 'Consumer Electronics'),
('GOOGL', 'SMART', 'USD', 'NASDAQ', 'STK', 'Alphabet Inc. Class A', 'Technology', 'Internet Content & Information'),
('MSFT', 'SMART', 'USD', 'NASDAQ', 'STK', 'Microsoft Corporation', 'Technology', 'Software'),
('AMZN', 'SMART', 'USD', 'NASDAQ', 'STK', 'Amazon.com Inc.', 'Consumer Discretionary', 'Internet & Direct Marketing Retail'),
('TSLA', 'SMART', 'USD', 'NASDAQ', 'STK', 'Tesla Inc.', 'Consumer Discretionary', 'Automobiles'),
('META', 'SMART', 'USD', 'NASDAQ', 'STK', 'Meta Platforms Inc.', 'Technology', 'Interactive Media & Services'),
('NVDA', 'SMART', 'USD', 'NASDAQ', 'STK', 'NVIDIA Corporation', 'Technology', 'Semiconductors'),
('NFLX', 'SMART', 'USD', 'NASDAQ', 'STK', 'Netflix Inc.', 'Communication Services', 'Entertainment'),

-- Major ETFs
('SPY', 'SMART', 'USD', 'ARCA', 'STK', 'SPDR S&P 500 ETF Trust', 'ETF', 'Large Blend'),
('QQQ', 'SMART', 'USD', 'NASDAQ', 'STK', 'Invesco QQQ Trust', 'ETF', 'Large Growth'),
('IWM', 'SMART', 'USD', 'ARCA', 'STK', 'iShares Russell 2000 ETF', 'ETF', 'Small Blend'),
('VTI', 'SMART', 'USD', 'ARCA', 'STK', 'Vanguard Total Stock Market ETF', 'ETF', 'Large Blend'),

-- Financial Stocks
('JPM', 'SMART', 'USD', 'NYSE', 'STK', 'JPMorgan Chase & Co.', 'Financial Services', 'Diversified Banks'),
('BAC', 'SMART', 'USD', 'NYSE', 'STK', 'Bank of America Corporation', 'Financial Services', 'Diversified Banks'),
('WFC', 'SMART', 'USD', 'NYSE', 'STK', 'Wells Fargo & Company', 'Financial Services', 'Diversified Banks'),

-- Energy Stocks
('XOM', 'SMART', 'USD', 'NYSE', 'STK', 'Exxon Mobil Corporation', 'Energy', 'Integrated Oil & Gas'),
('CVX', 'SMART', 'USD', 'NYSE', 'STK', 'Chevron Corporation', 'Energy', 'Integrated Oil & Gas')

ON CONFLICT (symbol, exchange, currency) DO NOTHING;

-- Insert sample strategy definitions
INSERT INTO strategies.strategy_definitions (name, description, version, parameters, active) VALUES
('Simple Moving Average Crossover', 'Basic SMA crossover strategy using 20 and 50 period moving averages', '1.0', 
 '{"short_period": 20, "long_period": 50, "position_size": 100}', TRUE),

('RSI Oversold/Overbought', 'RSI-based mean reversion strategy', '1.0',
 '{"rsi_period": 14, "oversold_threshold": 30, "overbought_threshold": 70, "position_size": 100}', TRUE),

('Bollinger Bands Breakout', 'Bollinger Bands breakout strategy', '1.0',
 '{"bb_period": 20, "bb_std": 2, "breakout_threshold": 0.02, "position_size": 100}', TRUE),

('Buy and Hold', 'Simple buy and hold strategy for benchmarking', '1.0',
 '{"rebalance_frequency": "monthly"}', TRUE)

ON CONFLICT (name) DO NOTHING;

-- Insert additional system configuration
INSERT INTO system.system_config (key, value, description, config_type) VALUES
('ibkr_host', 'host.docker.internal', 'IBKR TWS/Gateway host', 'STRING'),
('ibkr_port', '7497', 'IBKR TWS/Gateway port', 'INTEGER'),
('ibkr_client_id', '1', 'IBKR API client ID', 'INTEGER'),
('market_data_type', '1', 'Market data type (1=live, 3=delayed)', 'INTEGER'),
('default_symbol', 'AAPL', 'Default symbol for testing', 'STRING'),
('batch_size', '1000', 'Batch size for data processing', 'INTEGER'),
('max_retries', '3', 'Maximum retry attempts for API calls', 'INTEGER'),
('retry_delay', '5', 'Delay between retries in seconds', 'INTEGER')

ON CONFLICT (key) DO NOTHING;

-- Success message
DO $$
BEGIN
    RAISE NOTICE 'Sample data inserted successfully!';
    RAISE NOTICE 'Symbols: % records', (SELECT COUNT(*) FROM market_data.symbols);
    RAISE NOTICE 'Strategy definitions: % records', (SELECT COUNT(*) FROM strategies.strategy_definitions);
    RAISE NOTICE 'System config: % records', (SELECT COUNT(*) FROM system.system_config);
END $$;
