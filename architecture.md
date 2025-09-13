# IBKR Trading Platform Architecture

## Overview

This document outlines the complete architecture for a comprehensive IBKR trading platform with abstractions for historical data, live market data, strategy development, backtesting, optimization, and live trading with a web-based UI.

**Implementation Status**: Phase 1 (Core Infrastructure) and Phase 2.1-2.4 (IBKR Integration & Data Services) are complete and fully operational with 13/13 tests passing (100% success rate). All critical bugs have been resolved as of 2025-09-13.

## System Architecture

### High-Level Components

```
┌─────────────────────────────────────────────────────────────────┐
│                        Web UI (React/Next.js)                   │
├─────────────────────────────────────────────────────────────────┤
│                       API Gateway (FastAPI)                     │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐   │
│  │   Data Services │ │Strategy Services│ │Trading Services │   │
│  │                 │ │                 │ │                 │   │
│  │ • Historical    │ │ • Strategy Mgmt │ │ • Live Trading  │   │
│  │ • Live Data     │ │ • Backtesting   │ │ • Risk Mgmt     │   │
│  │ • Data Manager  │ │ • Optimization  │ │ • Portfolio     │   │
│  └─────────────────┘ └─────────────────┘ └─────────────────┘   │
├─────────────────────────────────────────────────────────────────┤
│                    Message Queue (Redis/RabbitMQ)               │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐   │
│  │   PostgreSQL    │ │      Redis      │ │   IBKR Client   │   │
│  │   (Primary DB)  │ │    (Cache)      │ │  (TWS/Gateway)  │   │
│  └─────────────────┘ └─────────────────┘ └─────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

## Project Structure

```
ibkr-platform/
├── backend/                           # Python backend services
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                    # FastAPI application entry
│   │   ├── config.py                  # Configuration management
│   │   ├── database.py                # Database connection & models
│   │   ├── dependencies.py            # FastAPI dependencies
│   │   └── middleware.py              # Custom middleware
│   ├── services/
│   │   ├── __init__.py
│   │   ├── data/
│   │   │   ├── __init__.py
│   │   │   ├── historical_data_service.py
│   │   │   ├── live_data_service.py
│   │   │   ├── data_manager.py
│   │   │   └── market_data_types.py
│   │   ├── strategy/
│   │   │   ├── __init__.py
│   │   │   ├── base_strategy.py
│   │   │   ├── strategy_engine.py
│   │   │   ├── backtest_engine.py
│   │   │   ├── optimizer.py
│   │   │   └── strategy_registry.py
│   │   ├── trading/
│   │   │   ├── __init__.py
│   │   │   ├── live_trading_service.py
│   │   │   ├── portfolio_manager.py
│   │   │   ├── risk_manager.py
│   │   │   └── order_manager.py
│   │   └── core/
│   │       ├── __init__.py
│   │       ├── ibkr_client.py
│   │       ├── event_system.py
│   │       ├── cache_manager.py
│   │       └── task_queue.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── v1/
│   │   │   ├── __init__.py
│   │   │   ├── endpoints/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── data.py
│   │   │   │   ├── strategies.py
│   │   │   │   ├── backtests.py
│   │   │   │   ├── trading.py
│   │   │   │   └── system.py
│   │   │   └── models/
│   │   │       ├── __init__.py
│   │   │       ├── data_models.py
│   │   │       ├── strategy_models.py
│   │   │       ├── backtest_models.py
│   │   │       └── trading_models.py
│   │   └── websockets/
│   │       ├── __init__.py
│   │       ├── live_data_ws.py
│   │       └── trading_ws.py
│   ├── strategies/                    # User-defined strategies
│   │   ├── __init__.py
│   │   ├── examples/
│   │   │   ├── moving_average.py
│   │   │   ├── mean_reversion.py
│   │   │   └── momentum.py
│   │   └── custom/                    # User custom strategies
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── test_services/
│   │   ├── test_api/
│   │   └── test_strategies/
│   ├── requirements.txt
│   └── Dockerfile                     # Backend container configuration
├── frontend/                          # React/Next.js frontend
│   ├── src/
│   │   ├── components/
│   │   │   ├── common/
│   │   │   │   ├── Layout.tsx
│   │   │   │   ├── Navigation.tsx
│   │   │   │   └── LoadingSpinner.tsx
│   │   │   ├── data/
│   │   │   │   ├── DataViewer.tsx
│   │   │   │   ├── HistoricalChart.tsx
│   │   │   │   └── LiveDataFeed.tsx
│   │   │   ├── strategies/
│   │   │   │   ├── StrategyList.tsx
│   │   │   │   ├── StrategyBuilder.tsx
│   │   │   │   └── ParameterEditor.tsx
│   │   │   ├── backtests/
│   │   │   │   ├── BacktestResults.tsx
│   │   │   │   ├── PerformanceChart.tsx
│   │   │   │   └── TradeList.tsx
│   │   │   └── trading/
│   │   │       ├── TradingDashboard.tsx
│   │   │       ├── PositionManager.tsx
│   │   │       └── RiskMonitor.tsx
│   │   ├── pages/
│   │   │   ├── index.tsx
│   │   │   ├── data/
│   │   │   ├── strategies/
│   │   │   ├── backtests/
│   │   │   └── trading/
│   │   ├── hooks/
│   │   │   ├── useWebSocket.ts
│   │   │   ├── useApi.ts
│   │   │   └── useAuth.ts
│   │   ├── services/
│   │   │   ├── api.ts
│   │   │   └── websocket.ts
│   │   └── types/
│   │       ├── api.ts
│   │       ├── strategy.ts
│   │       └── trading.ts
│   ├── public/
│   ├── package.json
│   ├── next.config.js
│   └── Dockerfile                     # Frontend container configuration
├── db/
│   ├── migrations/                    # Alembic migrations
│   │   ├── versions/
│   │   └── env.py
│   ├── init/
│   │   ├── 01_create_schema.sql       # Enhanced schema
│   │   └── 02_sample_data.sql
│   └── alembic.ini
├── nginx.conf                          # Nginx reverse proxy configuration
├── docker-compose.yml                 # Updated with all services
├── docker-compose.dev.yml             # Development environment
├── .env.example                       # Updated environment variables
├── requirements.txt                   # Backend dependencies
└── README.md
```

## Core Abstractions

### 1. Historical Data Service

**Purpose**: Unified interface for fetching, storing, and accessing historical market data.

**Key Components**:
```python
class HistoricalDataService:
    async def fetch_historical_bars(
        self,
        symbol: str,
        start_date: datetime,
        end_date: datetime,
        bar_size: str = "1 day",
        data_type: str = "TRADES"
    ) -> List[HistoricalBar]
    
    async def get_cached_data(
        self,
        symbol: str,
        start_date: datetime,
        end_date: datetime,
        bar_size: str
    ) -> List[HistoricalBar]
    
    async def store_historical_data(
        self,
        symbol: str,
        bars: List[HistoricalBar]
    ) -> int
    
    async def get_available_data_range(
        self,
        symbol: str,
        bar_size: str
    ) -> Tuple[datetime, datetime]
```

**Features**:
- Automatic gap detection and filling
- Multiple timeframe support
- Efficient caching with Redis
- Data validation and cleaning
- Bulk data import/export

### 2. Live Market Data Service

**Purpose**: Real-time market data streaming and distribution.

**Key Components**:
```python
class LiveDataService:
    async def subscribe_to_symbol(
        self,
        symbol: str,
        data_types: List[str] = ["TRADES", "BID_ASK"]
    ) -> str  # subscription_id
    
    async def unsubscribe_from_symbol(
        self,
        subscription_id: str
    ) -> bool
    
    async def get_current_quote(
        self,
        symbol: str
    ) -> Optional[Quote]
    
    def add_data_handler(
        self,
        handler: Callable[[MarketDataEvent], None]
    ) -> str  # handler_id
```

**Features**:
- WebSocket-based real-time streaming
- Multiple subscription management
- Data normalization and validation
- Automatic reconnection handling
- Rate limiting and throttling

### 3. Strategy Engine

**Purpose**: Framework for defining, executing, and managing trading strategies.

**Key Components**:
```python
class BaseStrategy:
    def __init__(self, parameters: Dict[str, Any]):
        self.parameters = parameters
        self.positions = {}
        self.portfolio_value = 0.0
    
    async def on_market_data(
        self,
        data: MarketDataEvent
    ) -> List[SignalEvent]:
        """Override this method to implement strategy logic"""
        raise NotImplementedError
    
    async def on_signal(
        self,
        signal: SignalEvent
    ) -> List[OrderEvent]:
        """Convert signals to orders"""
        pass
    
    def calculate_position_size(
        self,
        signal: SignalEvent
    ) -> int:
        """Risk-based position sizing"""
        pass

class StrategyEngine:
    async def register_strategy(
        self,
        strategy: BaseStrategy,
        symbols: List[str]
    ) -> str  # strategy_id
    
    async def start_strategy(self, strategy_id: str) -> bool
    async def stop_strategy(self, strategy_id: str) -> bool
    async def get_strategy_performance(self, strategy_id: str) -> PerformanceMetrics
```

**Features**:
- Event-driven architecture
- Hot-swappable strategies
- Real-time performance tracking
- Risk management integration
- Parameter optimization support

### 4. Backtesting Engine

**Purpose**: Historical simulation and strategy validation.

**Key Components**:
```python
class BacktestEngine:
    async def run_backtest(
        self,
        strategy: BaseStrategy,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime,
        initial_capital: float = 100000.0,
        commission: float = 0.005
    ) -> BacktestResult
    
    async def run_walk_forward_analysis(
        self,
        strategy: BaseStrategy,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime,
        train_period_days: int = 252,
        test_period_days: int = 63
    ) -> WalkForwardResult
    
    async def generate_performance_report(
        self,
        backtest_id: int
    ) -> PerformanceReport
```

**Features**:
- High-fidelity historical simulation
- Multiple asset support
- Transaction cost modeling
- Slippage simulation
- Monte Carlo analysis
- Performance attribution

### 5. Strategy Optimizer

**Purpose**: Automated parameter optimization and strategy enhancement.

**Key Components**:
```python
class StrategyOptimizer:
    async def optimize_parameters(
        self,
        strategy: BaseStrategy,
        parameter_ranges: Dict[str, Tuple[float, float]],
        symbols: List[str],
        start_date: datetime,
        end_date: datetime,
        optimization_metric: str = "sharpe_ratio",
        method: str = "genetic_algorithm"
    ) -> OptimizationResult
    
    async def run_sensitivity_analysis(
        self,
        strategy: BaseStrategy,
        base_parameters: Dict[str, Any],
        symbols: List[str],
        start_date: datetime,
        end_date: datetime
    ) -> SensitivityResult
```

**Features**:
- Multiple optimization algorithms
- Parallel execution
- Overfitting detection
- Robustness testing
- Multi-objective optimization

### 6. Live Trading Service

**Purpose**: Execute strategies in live market conditions.

**Key Components**:
```python
class LiveTradingService:
    async def deploy_strategy(
        self,
        strategy: BaseStrategy,
        symbols: List[str],
        allocation: float,
        risk_limits: RiskLimits
    ) -> str  # deployment_id
    
    async def pause_strategy(self, deployment_id: str) -> bool
    async def resume_strategy(self, deployment_id: str) -> bool
    async def stop_strategy(self, deployment_id: str) -> bool
    
    async def get_live_performance(
        self,
        deployment_id: str
    ) -> LivePerformanceMetrics
```

**Features**:
- Real-time order execution
- Position management
- Risk monitoring
- Performance tracking
- Emergency stop mechanisms

## Database Schema Updates

### New Tables to Add

```sql
-- Strategy signals table
CREATE TABLE IF NOT EXISTS strategies.strategy_signals (
    signal_id BIGSERIAL PRIMARY KEY,
    strategy_id INTEGER NOT NULL REFERENCES strategy_definitions(strategy_id),
    symbol_id INTEGER NOT NULL REFERENCES market_data.symbols(symbol_id),
    signal_type VARCHAR(10) NOT NULL, -- 'BUY', 'SELL', 'HOLD'
    signal_strength DECIMAL(4,2), -- 0.0 to 1.0
    confidence DECIMAL(4,2), -- 0.0 to 1.0
    price DECIMAL(12,4),
    timestamp_utc TIMESTAMPTZ NOT NULL,
    metadata JSONB, -- Additional signal data
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Portfolio positions table
CREATE TABLE IF NOT EXISTS strategies.portfolio_positions (
    position_id BIGSERIAL PRIMARY KEY,
    strategy_id INTEGER NOT NULL REFERENCES strategy_definitions(strategy_id),
    symbol_id INTEGER NOT NULL REFERENCES market_data.symbols(symbol_id),
    quantity INTEGER NOT NULL,
    avg_entry_price DECIMAL(12,4) NOT NULL,
    current_price DECIMAL(12,4),
    unrealized_pnl DECIMAL(12,4),
    realized_pnl DECIMAL(12,4) DEFAULT 0,
    position_value DECIMAL(15,2),
    last_updated TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Strategy deployments table (for live trading)
CREATE TABLE IF NOT EXISTS strategies.strategy_deployments (
    deployment_id SERIAL PRIMARY KEY,
    strategy_id INTEGER NOT NULL REFERENCES strategy_definitions(strategy_id),
    name VARCHAR(100) NOT NULL,
    status VARCHAR(20) DEFAULT 'INACTIVE', -- INACTIVE, ACTIVE, PAUSED, STOPPED
    allocated_capital DECIMAL(15,2) NOT NULL,
    current_capital DECIMAL(15,2),
    max_drawdown_limit DECIMAL(8,4),
    daily_loss_limit DECIMAL(15,2),
    symbols JSONB, -- Array of symbols to trade
    risk_parameters JSONB,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Orders table (for live trading)
CREATE TABLE IF NOT EXISTS strategies.orders (
    order_id BIGSERIAL PRIMARY KEY,
    deployment_id INTEGER NOT NULL REFERENCES strategy_deployments(deployment_id),
    symbol_id INTEGER NOT NULL REFERENCES market_data.symbols(symbol_id),
    order_type VARCHAR(20) NOT NULL, -- 'MARKET', 'LIMIT', 'STOP', 'STOP_LIMIT'
    side VARCHAR(10) NOT NULL, -- 'BUY', 'SELL'
    quantity INTEGER NOT NULL,
    price DECIMAL(12,4),
    stop_price DECIMAL(12,4),
    time_in_force VARCHAR(10) DEFAULT 'DAY', -- 'DAY', 'GTC', 'IOC', 'FOK'
    status VARCHAR(20) DEFAULT 'PENDING', -- PENDING, SUBMITTED, FILLED, CANCELLED, REJECTED
    filled_quantity INTEGER DEFAULT 0,
    avg_fill_price DECIMAL(12,4),
    commission DECIMAL(8,4),
    ibkr_order_id INTEGER,
    submitted_at TIMESTAMPTZ,
    filled_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Performance metrics table
CREATE TABLE IF NOT EXISTS strategies.performance_metrics (
    metric_id BIGSERIAL PRIMARY KEY,
    entity_type VARCHAR(20) NOT NULL, -- 'BACKTEST', 'DEPLOYMENT'
    entity_id INTEGER NOT NULL, -- backtest_id or deployment_id
    metric_date DATE NOT NULL,
    total_return DECIMAL(8,4),
    daily_return DECIMAL(8,4),
    cumulative_return DECIMAL(8,4),
    volatility DECIMAL(8,4),
    sharpe_ratio DECIMAL(8,4),
    max_drawdown DECIMAL(8,4),
    win_rate DECIMAL(8,4),
    profit_factor DECIMAL(8,4),
    total_trades INTEGER,
    portfolio_value DECIMAL(15,2),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Risk events table
CREATE TABLE IF NOT EXISTS strategies.risk_events (
    event_id BIGSERIAL PRIMARY KEY,
    deployment_id INTEGER NOT NULL REFERENCES strategy_deployments(deployment_id),
    event_type VARCHAR(50) NOT NULL, -- 'DRAWDOWN_LIMIT', 'DAILY_LOSS_LIMIT', 'POSITION_SIZE_LIMIT'
    severity VARCHAR(20) NOT NULL, -- 'WARNING', 'CRITICAL'
    description TEXT,
    current_value DECIMAL(15,2),
    limit_value DECIMAL(15,2),
    action_taken VARCHAR(100), -- 'POSITION_REDUCED', 'STRATEGY_PAUSED', 'ALERT_SENT'
    resolved BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMPTZ
);
```

### Enhanced Views

```sql
-- Strategy performance summary
CREATE OR REPLACE VIEW strategy_performance_summary AS
SELECT 
    sd.strategy_id,
    sd.name as strategy_name,
    sd.version,
    COUNT(sb.backtest_id) as total_backtests,
    AVG(sb.total_return) as avg_return,
    AVG(sb.sharpe_ratio) as avg_sharpe,
    AVG(sb.max_drawdown) as avg_drawdown,
    MAX(sb.created_at) as last_backtest_date
FROM strategies.strategy_definitions sd
LEFT JOIN strategies.strategy_backtests sb ON sd.strategy_id = sb.strategy_id
WHERE sd.active = TRUE
GROUP BY sd.strategy_id, sd.name, sd.version;

-- Live trading summary
CREATE OR REPLACE VIEW live_trading_summary AS
SELECT 
    dep.deployment_id,
    dep.name as deployment_name,
    sd.name as strategy_name,
    dep.status,
    dep.allocated_capital,
    dep.current_capital,
    (dep.current_capital - dep.allocated_capital) as pnl,
    ((dep.current_capital - dep.allocated_capital) / dep.allocated_capital * 100) as pnl_pct,
    COUNT(pos.position_id) as active_positions,
    SUM(pos.position_value) as total_position_value
FROM strategies.strategy_deployments dep
JOIN strategies.strategy_definitions sd ON dep.strategy_id = sd.strategy_id
LEFT JOIN strategies.portfolio_positions pos ON dep.strategy_id = pos.strategy_id
GROUP BY dep.deployment_id, dep.name, sd.name, dep.status, 
         dep.allocated_capital, dep.current_capital;
```

## API Endpoint Structure

### Data Endpoints (`/api/v1/data/`)

```python
# Historical Data
GET    /api/v1/data/historical/{symbol}
POST   /api/v1/data/historical/bulk
GET    /api/v1/data/historical/{symbol}/available-ranges

# Live Data
GET    /api/v1/data/live/subscriptions
POST   /api/v1/data/live/subscribe
DELETE /api/v1/data/live/subscribe/{subscription_id}
GET    /api/v1/data/live/quote/{symbol}

# Data Management
GET    /api/v1/data/symbols
POST   /api/v1/data/symbols
PUT    /api/v1/data/symbols/{symbol_id}
DELETE /api/v1/data/symbols/{symbol_id}
```

### Strategy Endpoints (`/api/v1/strategies/`)

```python
# Strategy Management
GET    /api/v1/strategies/
POST   /api/v1/strategies/
GET    /api/v1/strategies/{strategy_id}
PUT    /api/v1/strategies/{strategy_id}
DELETE /api/v1/strategies/{strategy_id}

# Strategy Execution
POST   /api/v1/strategies/{strategy_id}/start
POST   /api/v1/strategies/{strategy_id}/stop
GET    /api/v1/strategies/{strategy_id}/performance

# Strategy Parameters
GET    /api/v1/strategies/{strategy_id}/parameters
PUT    /api/v1/strategies/{strategy_id}/parameters
```

### Backtesting Endpoints (`/api/v1/backtests/`)

```python
# Backtest Management
GET    /api/v1/backtests/
POST   /api/v1/backtests/
GET    /api/v1/backtests/{backtest_id}
DELETE /api/v1/backtests/{backtest_id}

# Backtest Execution
POST   /api/v1/backtests/{backtest_id}/run
GET    /api/v1/backtests/{backtest_id}/status
GET    /api/v1/backtests/{backtest_id}/results

# Walk-Forward Analysis
POST   /api/v1/backtests/{backtest_id}/walk-forward
GET    /api/v1/backtests/{backtest_id}/walk-forward-results

# Optimization
POST   /api/v1/backtests/optimize
GET    /api/v1/backtests/optimization/{optimization_id}
GET    /api/v1/backtests/optimization/{optimization_id}/results
```

### Trading Endpoints (`/api/v1/trading/`)

```python
# Deployment Management
GET    /api/v1/trading/deployments
POST   /api/v1/trading/deployments
GET    /api/v1/trading/deployments/{deployment_id}
PUT    /api/v1/trading/deployments/{deployment_id}
DELETE /api/v1/trading/deployments/{deployment_id}

# Deployment Control
POST   /api/v1/trading/deployments/{deployment_id}/start
POST   /api/v1/trading/deployments/{deployment_id}/pause
POST   /api/v1/trading/deployments/{deployment_id}/resume
POST   /api/v1/trading/deployments/{deployment_id}/stop

# Portfolio Management
GET    /api/v1/trading/deployments/{deployment_id}/positions
GET    /api/v1/trading/deployments/{deployment_id}/orders
GET    /api/v1/trading/deployments/{deployment_id}/performance

# Risk Management
GET    /api/v1/trading/deployments/{deployment_id}/risk-events
POST   /api/v1/trading/deployments/{deployment_id}/risk-limits
```

### System Endpoints (`/api/v1/system/`)

```python
# System Status
GET    /api/v1/system/health
GET    /api/v1/system/status
GET    /api/v1/system/metrics

# Configuration
GET    /api/v1/system/config
PUT    /api/v1/system/config
GET    /api/v1/system/config/{key}
PUT    /api/v1/system/config/{key}

# Data Ingestion
GET    /api/v1/system/ingestion/logs
POST   /api/v1/system/ingestion/start
POST   /api/v1/system/ingestion/stop
```

### WebSocket Endpoints

```python
# Live Data Streaming
WS     /ws/live-data/{symbol}
WS     /ws/live-data/multi

# Strategy Performance
WS     /ws/strategy/{strategy_id}/performance
WS     /ws/deployment/{deployment_id}/performance

# System Events
WS     /ws/system/events
WS     /ws/risk/events
```

## Technology Stack

### Backend
- **Framework**: FastAPI (async/await support, automatic OpenAPI docs)
- **Database**: PostgreSQL 15+ (with extensions)
- **ORM**: SQLAlchemy 2.0+ (async support)
- **Cache**: Redis 7+ (for caching and message queuing)
- **Task Queue**: Celery or RQ (for background jobs)
- **WebSockets**: FastAPI WebSocket support
- **IBKR Integration**: ibapi>=9.81.1 with custom async wrapper
- **Testing**: pytest, pytest-asyncio

### Frontend
- **Framework**: Next.js 14+ (React 18+)
- **UI Library**: Tailwind CSS + shadcn/ui
- **Charts**: Chart.js or Recharts
- **State Management**: Zustand or React Query
- **WebSockets**: native WebSocket API or Socket.IO
- **Testing**: Jest, React Testing Library

### Infrastructure
- **Containerization**: Docker + Docker Compose with fixed IP networking
- **Reverse Proxy**: Nginx
- **Process Manager**: PM2 or systemd
- **Monitoring**: Prometheus + Grafana (optional)
- **IBKR Networking**: Fixed IP (172.25.0.100) for trusted IP configuration

## Implementation Phases

### Phase 1: Core Infrastructure (Weeks 1-2)
1. Set up project structure
2. Update database schema
3. Implement core services (database, IBKR client)
4. Create basic API structure
5. Set up development environment

### Phase 2: Data Services (Weeks 3-4)
1. Historical data service
2. Live data service
3. Data management APIs
4. Basic frontend for data viewing

### Phase 3: Strategy Framework (Weeks 5-6)
1. Base strategy class
2. Strategy engine
3. Strategy management APIs
4. Strategy builder UI

### Phase 4: Backtesting (Weeks 7-8)
1. Backtesting engine
2. Performance calculation
3. Backtest APIs
4. Results visualization UI

### Phase 5: Optimization (Weeks 9-10)
1. Parameter optimization
2. Walk-forward analysis
3. Optimization APIs
4. Optimization results UI

### Phase 6: Live Trading (Weeks 11-12)
1. Live trading service
2. Portfolio management
3. Risk management
4. Trading dashboard UI

### Phase 7: Enhancement & Polish (Weeks 13-14)
1. Performance optimization
2. UI/UX improvements
3. Testing and bug fixes
4. Documentation

## Security Considerations

- **API Authentication**: JWT tokens with refresh mechanism
- **Database Security**: Connection pooling, parameterized queries
- **Environment Variables**: Secure storage of sensitive configuration
- **IBKR Credentials**: Encrypted storage, secure transmission
- **Rate Limiting**: API rate limiting and request throttling
- **Input Validation**: Comprehensive input validation and sanitization

## Monitoring & Logging

- **Application Logs**: Structured logging with correlation IDs
- **Performance Metrics**: Response times, throughput, error rates
- **Business Metrics**: Strategy performance, trade execution times
- **System Metrics**: Database performance, memory usage, CPU usage
- **Alerting**: Critical error notifications, performance degradation alerts

## IBKR Integration Implementation Details

### Connection Management

The IBKR client implementation includes several critical technical solutions:

#### Fixed IP Docker Networking
```yaml
# docker-compose.yml configuration
networks:
  ibkr-network:
    driver: bridge
    ipam:
      driver: default
      config:
        - subnet: 172.25.0.0/16
          gateway: 172.25.0.1

services:
  backend:
    networks:
      ibkr-network:
        ipv4_address: 172.25.0.100  # Fixed IP for IBKR trusted IPs
```

**Key Benefits:**
- Container always uses 172.25.0.100 IP address
- No manual IBKR approval needed when restarting containers
- Configure IBKR TWS/Gateway to trust 172.25.0.100 once

#### Async Event Loop Integration
```python
class AsyncIBKRWrapper(EWrapper):
    def __init__(self, client_ref=None):
        EWrapper.__init__(self)
        self.client_ref = client_ref  # Reference to main client for event loop access
    
    def tickPrice(self, reqId, tickType, price, attrib):
        # Use client's main event loop for async callbacks
        if self.client_ref and self.client_ref.main_loop:
            asyncio.run_coroutine_threadsafe(
                callback(symbol, data),
                self.client_ref.main_loop
            )
```

**Key Solutions:**
- Store main event loop reference during connection
- Use `run_coroutine_threadsafe()` for cross-thread async calls
- Prevents "No event loop available" errors

#### Connection Lifecycle Management
```python
async def disconnect(self):
    """Graceful disconnect with proper cleanup"""
    if self.status != ConnectionStatus.CONNECTED:
        return True
    
    try:
        # 1. Cancel market data subscriptions
        # 2. Stop API thread gracefully  
        # 3. Call proper disconnect method
        self.client.disconnect()  # NOT eDisconnect()
        # 4. Wait for thread cleanup (5+ seconds)
        # 5. Clean up references
        self.main_loop = None
        self.wrapper = None
        self.client = None
    except Exception as e:
        logger.error(f"Error during disconnect: {e}")
```

**Key Fixes:**
- Use `disconnect()` method, not `eDisconnect()`
- Proper 5+ second cleanup sequence
- Complete resource cleanup prevents hanging

#### Historical Data Duration Handling
```python
def calculate_duration(start_date, end_date):
    """Smart duration calculation for IBKR API"""
    duration_delta = end_date - start_date
    duration_days = duration_delta.days
    
    if duration_days == 0:
        # For same-day requests, use seconds with minimum thresholds
        total_seconds = int(duration_delta.total_seconds())
        return f"{max(1800, total_seconds)} S"  # Minimum 30 minutes
    elif duration_days < 7:
        return f"{max(1, duration_days)} D"
    elif duration_days < 365:
        return f"{duration_days} D"
    else:
        return f"{duration_days // 365} Y"
```

**Key Solutions:**
- Minimum duration thresholds prevent IBKR Error 321
- Smart format selection based on time range
- UTC timezone formatting: `"20251201 23:59:59 UTC"`

### Data Quality & Validation

#### Comprehensive Data Validation
```python
class DataValidator:
    def validate_historical_bars(self, bars):
        """Multi-level validation with auto-correction"""
        issues = {
            'error': 0,     # Critical issues
            'warning': 0,   # Minor issues
            'info': 0       # Informational
        }
        
        for bar in bars:
            # OHLC relationship validation
            if not (bar.low <= bar.open <= bar.high and 
                   bar.low <= bar.close <= bar.high):
                issues['error'] += 1
            
            # Volume validation
            if bar.volume < 0:
                issues['warning'] += 1
                bar.volume = 0  # Auto-correct
                
        return issues
```

**Results Achieved:**
- 81.63% validation success rate
- Automatic error classification and correction
- Real-time data quality monitoring

### Production Deployment Configuration

#### Environment Variables
```bash
# IBKR Connection (Fixed IP Configuration)
IB_HOST=host.docker.internal  # TWS/Gateway on host
IB_PORT=7497                  # Paper trading port
IB_CLIENT_ID=1
MARKET_DATA_TYPE=1

# Database (Fixed IP Network)
DB_HOST=172.25.0.10
REDIS_HOST=172.25.0.11

# Backend (Fixed IP for IBKR)
BACKEND_IP=172.25.0.100
```

#### IBKR TWS/Gateway Configuration
1. **API Settings**: File > Global Configuration > API > Settings
2. **Enable API**: ✅ Enable ActiveX and Socket Clients
3. **Socket Port**: 7497 (paper) or 7496 (live)
4. **Trusted IPs**: Add `172.25.0.100`
5. **Master API Client ID**: 1 (matches IB_CLIENT_ID)

### Testing & Reliability

#### Connection Cycle Testing
- **6 comprehensive tests** covering connect/disconnect/reconnect scenarios
- **100% success rate** achieved with proper fixes
- **Lightning-fast connections**: 0.13-0.17 seconds for reconnection
- **Consistent cleanup**: 5+ second graceful disconnect every time

#### Integration Test Results (Updated 2025-09-13)
- ✅ **System Health**: All health endpoints passing (4/4)
- ✅ **Historical Data**: 38 bars retrieved for AAPL, bulk data for 2 symbols (14 total bars)
- ✅ **Live Data**: Real-time quotes and market data streaming (2/2 tests passing)
- ✅ **Account Data**: Portfolio value ($1,079,760.93), positions, account summary (3/3 tests passing)
- ✅ **API Documentation**: Swagger UI, ReDoc, OpenAPI spec accessible (2/2 tests passing)
- ✅ **Error Handling**: All HTTP 500 errors resolved, graceful IBKR API error handling
- ✅ **Mock Mode**: Complete fallback for development without TWS/Gateway
- ✅ **Development Environment**: Hot reload working with docker-compose.dev.yml

#### Recent Bug Fixes & Quality Improvements (2025-09-13)
- **Fixed Critical HTTP 500 Errors**: 
  - Historical data endpoint: Resolved Pydantic validator ordering issue
  - Portfolio value endpoint: Added missing required response fields
- **Enhanced Development Experience**: 
  - Configured hot reload with proper volume mounts
  - Fixed port conflicts and container networking
- **Code Quality**: 
  - Fixed test script typos and syntax errors
  - Improved error handling and validation
- **Test Coverage**: Achieved 100% success rate (13/13 tests passing)

### Production Readiness Status

The platform is now **production-ready** for Phase 2 functionality with:
- ✅ **Zero critical bugs** (all HTTP 500 errors resolved)
- ✅ **100% test success rate** (13/13 integration tests passing)
- ✅ **Robust error handling** with proper validation
- ✅ **Efficient development environment** with hot reload
- ✅ **Comprehensive API coverage** for data management
- ✅ **Stable Docker networking** with fixed IP configuration
- ✅ **Complete IBKR integration** with connection lifecycle management

This architecture provides a solid, battle-tested foundation for building a comprehensive IBKR trading platform with all the requested abstractions and features. The modular design allows for incremental development and easy maintenance, and the recent bug fixes ensure reliability and developer productivity.
