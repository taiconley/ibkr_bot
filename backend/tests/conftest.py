"""
Pytest configuration and fixtures for the IBKR Trading Platform test suite.

This module provides common fixtures and configuration for all tests.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock, AsyncMock, patch
from typing import Dict, Any, List
import os
import sys

# Add the backend directory to the Python path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, backend_dir)

from fastapi.testclient import TestClient
from httpx import AsyncClient
import pytest_asyncio

from app.main import app


# Event loop fixture for async tests
@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


# Authentication fixtures
@pytest.fixture
def mock_user():
    """Mock user data."""
    return {
        "user_id": 1,
        "username": "test_user",
        "email": "test@example.com",
        "role": "trader",
        "is_active": True,
        "created_at": datetime.now()
    }


@pytest.fixture
def mock_admin_user():
    """Mock admin user data."""
    return {
        "user_id": 2,
        "username": "admin_user",
        "email": "admin@example.com",
        "role": "admin",
        "is_active": True,
        "created_at": datetime.now()
    }


@pytest.fixture
def auth_headers():
    """Mock authentication headers for regular user."""
    return {"Authorization": "Bearer mock_token"}


@pytest.fixture
def admin_headers():
    """Mock authentication headers for admin user."""
    return {"Authorization": "Bearer mock_admin_token"}


@pytest.fixture
def write_headers():
    """Mock authentication headers for write operations."""
    return {"Authorization": "Bearer mock_write_token"}


# Test client fixtures
@pytest.fixture
def test_client():
    """FastAPI test client."""
    return TestClient(app)


@pytest.fixture
async def async_client():
    """Async HTTP client for testing."""
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client


# Mock authentication dependency
@pytest.fixture(autouse=True)
def mock_auth_dependencies():
    """Mock all authentication dependencies."""
    with patch('app.dependencies.get_current_user_from_token') as mock_get_user:
        with patch('app.dependencies.require_read') as mock_require_read:
            with patch('app.dependencies.require_write') as mock_require_write:
                with patch('app.dependencies.require_admin') as mock_require_admin:
                    
                    # Configure mocks
                    mock_user_data = {
                        "user_id": 1,
                        "username": "test_user",
                        "role": "trader",
                        "is_active": True
                    }
                    
                    mock_get_user.return_value = mock_user_data
                    mock_require_read.return_value = mock_user_data
                    mock_require_write.return_value = mock_user_data
                    mock_require_admin.return_value = mock_user_data
                    
                    yield {
                        'get_user': mock_get_user,
                        'require_read': mock_require_read,
                        'require_write': mock_require_write,
                        'require_admin': mock_require_admin
                    }


# Database fixtures
@pytest.fixture
def mock_db_session():
    """Mock database session."""
    session = Mock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.close = AsyncMock()
    session.get = AsyncMock()
    session.add = Mock()
    session.flush = AsyncMock()
    return session


@pytest.fixture(autouse=True)
def mock_database():
    """Mock database dependencies."""
    with patch('app.database.get_db') as mock_get_db:
        mock_session = Mock()
        mock_session.execute = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.rollback = AsyncMock()
        mock_session.close = AsyncMock()
        mock_session.get = AsyncMock()
        mock_session.add = Mock()
        mock_session.flush = AsyncMock()
        
        # Make get_db return an async generator
        async def mock_db_generator():
            yield mock_session
        
        mock_get_db.return_value = mock_db_generator()
        yield mock_session


# Service fixtures
@pytest.fixture
def mock_ibkr_client():
    """Mock IBKR client."""
    client = Mock()
    client.connect = AsyncMock(return_value=True)
    client.disconnect = AsyncMock(return_value=True)
    client.health_check = AsyncMock(return_value=True)
    client.get_historical_data = AsyncMock(return_value=[])
    client.get_account_info = AsyncMock(return_value={})
    client.subscribe_market_data = AsyncMock(return_value="sub_123")
    client.unsubscribe_market_data = AsyncMock()
    client.place_order = AsyncMock(return_value=12345)
    client.get_positions = AsyncMock(return_value=[])
    client.status = "connected"
    client.mock_mode = True
    return client


@pytest.fixture
def mock_cache_manager():
    """Mock cache manager."""
    cache = Mock()
    cache.get = AsyncMock(return_value=None)
    cache.set = AsyncMock(return_value=True)
    cache.delete = AsyncMock(return_value=True)
    cache.clear_pattern = AsyncMock(return_value=10)
    cache.health_check = AsyncMock(return_value=True)
    cache.initialize = AsyncMock()
    cache.close = AsyncMock()
    return cache


@pytest.fixture
def mock_event_dispatcher():
    """Mock event dispatcher."""
    dispatcher = Mock()
    dispatcher.emit = AsyncMock()
    dispatcher.subscribe = Mock()
    dispatcher.unsubscribe = Mock()
    dispatcher.get_stats = Mock(return_value={})
    return dispatcher


# Data fixtures
@pytest.fixture
def sample_historical_bars():
    """Sample historical bars data."""
    from api.v1.models.data_models import HistoricalBar
    
    return [
        HistoricalBar(
            timestamp=datetime.now() - timedelta(days=2),
            open_price="149.50",
            high_price="151.00",
            low_price="148.00",
            close_price="150.25",
            volume=1200000,
            wap="149.75",
            trade_count=5500
        ),
        HistoricalBar(
            timestamp=datetime.now() - timedelta(days=1),
            open_price="150.25",
            high_price="152.50",
            low_price="149.75",
            close_price="151.80",
            volume=1100000,
            wap="151.00",
            trade_count=5200
        )
    ]


@pytest.fixture
def sample_quote_data():
    """Sample quote data."""
    from api.v1.models.data_models import QuoteData
    
    return QuoteData(
        symbol="AAPL",
        bid_price="151.75",
        ask_price="151.80",
        bid_size=100,
        ask_size=200,
        last_price="151.78",
        last_size=50,
        volume=1500000,
        timestamp=datetime.now()
    )


@pytest.fixture
def sample_account_summary():
    """Sample account summary data."""
    from api.v1.models.trading_models import AccountSummary
    
    return AccountSummary(
        account_id="DU123456",
        account_type="PAPER",
        net_liquidation=Decimal("100000.00"),
        available_funds=Decimal("95000.00"),
        buying_power=Decimal("190000.00"),
        maintenance_margin=Decimal("5000.00"),
        day_trades_remaining=3,
        currency="USD",
        last_updated=datetime.now()
    )


@pytest.fixture
def sample_positions():
    """Sample positions data."""
    from api.v1.models.trading_models import Position
    
    return [
        Position(
            symbol="AAPL",
            quantity=100,
            avg_cost=Decimal("220.50"),
            market_price=Decimal("225.75"),
            market_value=Decimal("22575.00"),
            unrealized_pnl=Decimal("525.00"),
            realized_pnl=Decimal("0.00"),
            currency="USD",
            last_updated=datetime.now()
        ),
        Position(
            symbol="GOOGL",
            quantity=50,
            avg_cost=Decimal("165.25"),
            market_price=Decimal("168.90"),
            market_value=Decimal("8445.00"),
            unrealized_pnl=Decimal("182.50"),
            realized_pnl=Decimal("0.00"),
            currency="USD",
            last_updated=datetime.now()
        )
    ]


@pytest.fixture
def sample_orders():
    """Sample orders data."""
    from api.v1.models.trading_models import Order, OrderSide, OrderType, OrderStatus
    
    return [
        Order(
            order_id=12345,
            symbol="AAPL",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=100,
            price=Decimal("220.00"),
            status=OrderStatus.FILLED,
            filled_quantity=100,
            avg_fill_price=Decimal("220.50"),
            commission=Decimal("1.00"),
            timestamp=datetime.now() - timedelta(hours=1)
        ),
        Order(
            order_id=12346,
            symbol="GOOGL",
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            quantity=50,
            status=OrderStatus.FILLED,
            filled_quantity=50,
            avg_fill_price=Decimal("165.25"),
            commission=Decimal("0.50"),
            timestamp=datetime.now() - timedelta(hours=2)
        )
    ]


# Utility fixtures
@pytest.fixture
def mock_datetime():
    """Mock datetime for consistent testing."""
    fixed_datetime = datetime(2023, 12, 1, 12, 0, 0)
    with patch('datetime.datetime') as mock_dt:
        mock_dt.now.return_value = fixed_datetime
        mock_dt.side_effect = lambda *args, **kw: datetime(*args, **kw)
        yield fixed_datetime


@pytest.fixture
def suppress_logs():
    """Suppress logging during tests."""
    import logging
    logging.getLogger().setLevel(logging.CRITICAL)
    yield
    logging.getLogger().setLevel(logging.INFO)


# Cleanup fixtures
@pytest.fixture(autouse=True)
def cleanup_after_test():
    """Clean up after each test."""
    yield
    # Any cleanup code here
    pass


# Performance testing fixtures
@pytest.fixture
def performance_timer():
    """Timer for performance testing."""
    import time
    
    class Timer:
        def __init__(self):
            self.start_time = None
            self.end_time = None
        
        def start(self):
            self.start_time = time.time()
        
        def stop(self):
            self.end_time = time.time()
        
        @property
        def elapsed(self):
            if self.start_time and self.end_time:
                return self.end_time - self.start_time
            return None
    
    return Timer()


# Parameterized test fixtures
@pytest.fixture(params=["AAPL", "GOOGL", "MSFT", "AMZN"])
def sample_symbol(request):
    """Parameterized fixture for testing multiple symbols."""
    return request.param


@pytest.fixture(params=["1 day", "1 hour", "5 mins"])
def sample_bar_size(request):
    """Parameterized fixture for testing multiple bar sizes."""
    return request.param


@pytest.fixture(params=["TRADES", "MIDPOINT", "BID", "ASK"])
def sample_data_type(request):
    """Parameterized fixture for testing multiple data types."""
    return request.param
