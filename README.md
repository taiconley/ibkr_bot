# IBKR Trading Platform

A comprehensive trading platform with strategy development, backtesting, and live trading capabilities built with FastAPI, Next.js, and PostgreSQL. Features JWT authentication, real-time market data, and a complete REST API with WebSocket support.

## Prerequisites

1. **Interactive Brokers TWS or IB Gateway** running on your local machine
2. **Docker** and **Docker Compose** installed
3. **Paper trading account** (recommended for testing)
4. **DBeaver** or another PostgreSQL client (optional, for database management)

## Quick Start

1. **Create your environment file:**
   ```bash
   cp .env.example .env
   # Edit .env with your secure credentials (DB_PASSWORD, SECRET_KEY, etc.)
   ```

2. **Start TWS/IB Gateway** on your local machine
   - Make sure API connections are enabled
   - Note the port (default: 7497 for paper, 7496 for live)

3. **Start the complete stack:**
   ```bash
   docker compose up -d
   ```

4. **View logs:**
   ```bash
   docker compose logs -f backend
   ```

5. **Access the application:**
   - Frontend: http://localhost:8082
   - Backend API: http://localhost:8082/api
   - API Documentation: http://localhost:8082/docs
   - Alternative Docs: http://localhost:8082/redoc

6. **Login to the application:**
   - **Admin**: username: `admin`, password: `admin123`
   - **Trader**: username: `trader`, password: `trader123`

7. **Connect to PostgreSQL with DBeaver:**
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

## Features

### Phase 1 Complete - Core Infrastructure ✅
1. **FastAPI Backend** - Async REST API with comprehensive middleware
2. **JWT Authentication** - Complete user management with role-based permissions
3. **PostgreSQL Database** - Enhanced schema for trading data and strategies
4. **Redis Cache** - High-performance caching and session management
5. **API Documentation** - Interactive Swagger UI and ReDoc documentation
6. **Event System** - Comprehensive event-driven architecture
7. **Security** - CORS, rate limiting, security headers, and CSP
8. **System Monitoring** - Health checks, metrics, and configuration management

### Phase 2 Complete - Data Services ✅ (All Issues Fixed - 13/13 Tests Passing)
1. **IBKR Integration** - Complete async wrapper with connection management
2. **Historical Data Service** - 38 bars per symbol with gap detection and filling
3. **Live Data Streaming** - Real-time market data subscriptions and WebSocket support
4. **Account Management** - Portfolio value, positions, account summary (all working)
5. **Symbol Management** - CRUD operations for trading symbols
6. **Data Validation** - Comprehensive validation with auto-correction
7. **WebSocket APIs** - Real-time streaming for market data and account updates
8. **Development Environment** - Hot reload with docker-compose.dev.yml
9. **Bug-Free Operation** - All HTTP 500 errors resolved, 100% test success rate

**Recent Fixes (2025-09-13):**
- ✅ Fixed Historical Data HTTP 500 (Pydantic validator order issue)
- ✅ Fixed Portfolio Value HTTP 500 (missing required fields)
- ✅ Configured hot reload development environment
- ✅ Fixed test script typos and syntax errors

### Coming in Phase 3+ - Trading Features
- Strategy development framework
- Backtesting engine
- Live trading capabilities
- Risk management

## API Endpoints

### Authentication (`/api/v1/auth/`)
- `POST /login` - User authentication with JWT tokens
- `POST /refresh` - Token refresh
- `POST /logout` - User logout  
- `GET /me` - Current user information
- `GET /users` - List users (admin only)
- User management endpoints for admins

### System (`/api/v1/system/`)
- `GET /health` - Comprehensive health checks
- `GET /status` - System status and uptime
- `GET /metrics` - Real-time system metrics (authenticated)
- `GET /config` - System configuration (admin only)
- `GET /logs` - System logs (admin only)

### Data (`/api/v1/data/`) ✅ Phase 2 Complete (All Working)
- `POST /api/v1/data/historical` - Single symbol historical data ✅ 38 bars retrieved
- `POST /api/v1/data/historical/bulk` - Bulk historical data ✅ Multiple symbols
- `GET /api/v1/data/live/subscriptions` - Active subscriptions ✅ Working
- `POST /api/v1/data/subscribe` - Live market data subscriptions ✅ Working
- `GET /api/v1/data/symbols` - Symbol management ✅ Working

### Account (`/api/v1/account/`) ✅ Phase 2 Complete (All Working)  
- `GET /api/v1/account/summary` - Account summary ✅ DU7084660, Net: $1,079,760.93
- `GET /api/v1/account/positions` - Current positions ✅ Working
- `GET /api/v1/account/portfolio-value` - Portfolio value ✅ Fixed and working

### Strategies & Trading - Coming in Phase 3+
- Strategy management
- Backtesting
- Live trading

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

## Testing

### Quick Test
Run the comprehensive integration test suite:
```bash
docker compose exec backend python test_docker_simple.py
```

Expected results: **13/13 tests passing (100% success rate)**
- ✅ System Health: 4/4 tests passing  
- ✅ Historical Data: 2/2 tests passing (38 bars for AAPL, bulk data working)
- ✅ Account Endpoints: 3/3 tests passing (summary, positions, portfolio value)
- ✅ Live Data: 2/2 tests passing (subscriptions, quotes)
- ✅ API Documentation: 2/2 tests passing (Swagger UI, OpenAPI spec)

### Development with Hot Reload
For efficient development with automatic code reloading:
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up
```

This enables:
- ✅ Live code reloading when you edit files
- ✅ Volume mounts for backend and frontend
- ✅ All network configurations and environment variables
- ✅ Port 8082 access with fixed IP networking

## Troubleshooting

### Connection Issues
- Ensure TWS/Gateway is running and API is enabled
- Check that the port number matches your TWS/Gateway settings
- For Docker Desktop, use `host.docker.internal` instead of `127.0.0.1`
- **Fixed IP Configuration**: Container uses 172.25.0.100 - add this to IBKR trusted IPs

### API Errors (All Fixed as of 2025-09-13)
- ✅ **Historical Data HTTP 500**: Fixed Pydantic validator order issue
- ✅ **Portfolio Value HTTP 500**: Fixed missing required response fields  
- ✅ **Test Script Errors**: Fixed typos and syntax errors
- ✅ **Hot Reload Issues**: Fixed docker-compose.dev.yml configuration

### No Data Returned
- Check your market data subscriptions
- Try `MARKET_DATA_TYPE=4` for delayed-frozen data (no subscription required)
- Verify the symbol is valid and trading

### Permission Errors
- Ensure your IBKR account has market data permissions
- Check that the client ID is unique and not in use
- Add 172.25.0.100 to IBKR trusted IP addresses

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
docker compose up postgres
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
