# IBKR Data Pipeline with PostgreSQL

A comprehensive Python application for collecting, storing, and analyzing Interactive Brokers market data with PostgreSQL as the central storage layer.

## Prerequisites

1. **Interactive Brokers TWS or IB Gateway** running on your local machine
2. **Docker** and **Docker Compose** installed
3. **Paper trading account** (recommended for testing)
4. **DBeaver** or another PostgreSQL client (optional, for database management)

## Quick Start

1. **Start TWS/IB Gateway** on your local machine
   - Make sure API connections are enabled
   - Note the port (default: 7497 for paper, 7496 for live)

2. **Start the complete stack (PostgreSQL + IBKR app):**
   ```bash
   docker-compose up --build
   ```

3. **View logs:**
   ```bash
   docker-compose logs -f
   ```

4. **Connect to PostgreSQL with DBeaver:**
   - Host: `localhost`
   - Port: `5432`
   - Database: `ibkr_data`
   - Username: `ibkr_user`
   - Password: `ibkr_password`

## Configuration

### Environment Variables

Copy `.env.example` to `.env` and modify as needed:

```bash
cp .env.example .env
```

Key settings:

**IBKR Connection:**
- `IB_HOST`: Host where TWS/Gateway is running (127.0.0.1 for localhost)
- `IB_PORT`: Port number (7497 for paper, 7496 for live)
- `SYMBOL`: Stock symbol to test (default: AAPL)
- `MARKET_DATA_TYPE`: Data type (1=live, 3=delayed, 4=delayed-frozen)

**Database Connection:**
- `DB_HOST`: PostgreSQL host (postgres for Docker, localhost for local)
- `DB_PORT`: PostgreSQL port (default: 5432)
- `DB_NAME`: Database name (default: ibkr_data)
- `DB_USER`: Database username (default: ibkr_user)
- `DB_PASSWORD`: Database password (default: ibkr_password)

### Docker Desktop (Mac/Windows)

If using Docker Desktop, uncomment the alternative configuration in `docker-compose.yml` and change `IB_HOST` to `host.docker.internal`.

## What It Does

1. **Connects** to IBKR TWS/Gateway
2. **Streams live data** for the specified symbol
3. **Fetches historical data** (1 day of 5-minute bars by default)
4. **Stores data** in PostgreSQL database with optimized schema
5. **Displays results** with clear formatting
6. **Cleanly disconnects**

## Database Schema

The PostgreSQL database includes three main schemas:

### `market_data` Schema
- **`symbols`**: Reference table for all traded instruments
- **`real_time_ticks`**: Individual tick data (price, volume, timestamp)
- **`real_time_quotes`**: Best bid/offer quotes
- **`historical_bars`**: OHLCV bars for various timeframes
- **`daily_bars`**: Daily aggregated data with performance metrics

### `strategies` Schema
- **`strategy_definitions`**: Strategy configurations and parameters
- **`strategy_backtests`**: Backtest results and performance metrics
- **`strategy_trades`**: Individual trades from backtests or live trading

### `system` Schema
- **`data_ingestion_log`**: Tracking data collection processes
- **`system_config`**: Application configuration and settings

## Useful Queries

```sql
-- View latest quotes for all symbols
SELECT * FROM latest_quotes ORDER BY symbol;

-- Get daily performance summary
SELECT * FROM daily_performance 
WHERE trade_date >= CURRENT_DATE - INTERVAL '7 days'
ORDER BY trade_date DESC, symbol;

-- Check data ingestion status
SELECT * FROM system.data_ingestion_log 
ORDER BY created_at DESC LIMIT 10;
```

## Troubleshooting

### Connection Issues
- Ensure TWS/Gateway is running and API is enabled
- Check that the port number matches your TWS/Gateway settings
- For Docker Desktop, use `host.docker.internal` instead of `127.0.0.1`

### No Data Returned
- Check your market data subscriptions
- Try `MARKET_DATA_TYPE=4` for delayed-frozen data (no subscription required)
- Verify the symbol is valid and trading

### Permission Errors
- Ensure your IBKR account has market data permissions
- Check that the client ID is unique and not in use

## Files

- `app.py` - Main application code
- `Dockerfile` - Container configuration  
- `docker-compose.yml` - Docker Compose configuration with PostgreSQL
- `requirements.txt` - Python dependencies including PostgreSQL drivers
- `.env.example` - Environment variables template
- `db/init/` - Database initialization scripts
  - `01_create_schema.sql` - Complete database schema
  - `02_sample_data.sql` - Sample data for testing

## Database Management

### Starting Just PostgreSQL
```bash
docker-compose up postgres
```

### Connecting to PostgreSQL
```bash
# Using psql
docker exec -it ibkr-postgres psql -U ibkr_user -d ibkr_data

# Using DBeaver or pgAdmin
Host: localhost
Port: 5432
Database: ibkr_data
Username: ibkr_user
Password: ibkr_password
```

### Database Backup and Restore
```bash
# Backup
docker exec ibkr-postgres pg_dump -U ibkr_user ibkr_data > backup.sql

# Restore
cat backup.sql | docker exec -i ibkr-postgres psql -U ibkr_user -d ibkr_data
```
