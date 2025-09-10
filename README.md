# IBKR Data Connection Test

A simple Python application to test connectivity to Interactive Brokers TWS/Gateway and retrieve live and historical market data.

## Prerequisites

1. **Interactive Brokers TWS or IB Gateway** running on your local machine
2. **Docker** and **Docker Compose** installed
3. **Paper trading account** (recommended for testing)

## Quick Start

1. **Start TWS/IB Gateway** on your local machine
   - Make sure API connections are enabled
   - Note the port (default: 7497 for paper, 7496 for live)

2. **Run the data test:**
   ```bash
   docker-compose up --build
   ```

3. **View logs:**
   ```bash
   docker-compose logs -f
   ```

## Configuration

### Environment Variables

Copy `.env.example` to `.env` and modify as needed:

```bash
cp .env.example .env
```

Key settings:
- `IB_HOST`: Host where TWS/Gateway is running (127.0.0.1 for localhost)
- `IB_PORT`: Port number (7497 for paper, 7496 for live)
- `SYMBOL`: Stock symbol to test (default: AAPL)
- `MARKET_DATA_TYPE`: Data type (1=live, 3=delayed, 4=delayed-frozen)

### Docker Desktop (Mac/Windows)

If using Docker Desktop, uncomment the alternative configuration in `docker-compose.yml` and change `IB_HOST` to `host.docker.internal`.

## What It Does

1. **Connects** to IBKR TWS/Gateway
2. **Streams live data** for the specified symbol
3. **Fetches historical data** (1 day of 5-minute bars by default)
4. **Displays results** with clear formatting
5. **Cleanly disconnects**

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
- `docker-compose.yml` - Docker Compose configuration
- `requirements.txt` - Python dependencies
- `.env.example` - Environment variables template
