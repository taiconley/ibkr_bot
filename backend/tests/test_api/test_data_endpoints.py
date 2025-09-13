"""
Comprehensive test suite for Data Management API endpoints.

Tests all historical data, live data, and symbol management endpoints
with various scenarios including success cases, error handling, and edge cases.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch, AsyncMock
from fastapi.testclient import TestClient
from httpx import AsyncClient

from app.main import app
from services.data.historical_data_service import historical_data_service
from services.data.live_data_service import live_data_service
from api.v1.models.data_models import HistoricalBar, QuoteData


class TestHistoricalDataEndpoints:
    """Test suite for historical data endpoints."""
    
    @pytest.fixture
    def auth_headers(self):
        """Mock authentication headers."""
        return {"Authorization": "Bearer mock_token"}
    
    @pytest.fixture
    def mock_historical_bars(self):
        """Mock historical bars data."""
        return [
            HistoricalBar(
                timestamp=datetime.now() - timedelta(days=1),
                open_price="150.00",
                high_price="155.00",
                low_price="149.00",
                close_price="154.00",
                volume=1000000,
                wap="152.50",
                trade_count=5000
            ),
            HistoricalBar(
                timestamp=datetime.now(),
                open_price="154.00",
                high_price="156.00",
                low_price="153.00",
                close_price="155.50",
                volume=800000,
                wap="154.75",
                trade_count=4500
            )
        ]
    
    @pytest.mark.asyncio
    async def test_get_historical_data_success(self, auth_headers, mock_historical_bars):
        """Test successful historical data retrieval."""
        with patch.object(historical_data_service, 'fetch_historical_bars', return_value=mock_historical_bars):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/data/historical",
                    json={
                        "symbol": "AAPL",
                        "start_date": (datetime.now() - timedelta(days=30)).isoformat(),
                        "end_date": datetime.now().isoformat(),
                        "bar_size": "1 day",
                        "data_type": "TRADES"
                    },
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert data["symbol"] == "AAPL"
        assert len(data["bars"]) == 2
        assert data["total_bars"] == 2
    
    @pytest.mark.asyncio
    async def test_get_historical_data_invalid_symbol(self, auth_headers):
        """Test historical data with invalid symbol."""
        async with AsyncClient(app=app, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/data/historical",
                json={
                    "symbol": "INVALID123",
                    "start_date": (datetime.now() - timedelta(days=30)).isoformat(),
                    "end_date": datetime.now().isoformat(),
                    "bar_size": "1 day",
                    "data_type": "TRADES"
                },
                headers=auth_headers
            )
        
        assert response.status_code == 400
    
    @pytest.mark.asyncio
    async def test_get_historical_data_invalid_date_range(self, auth_headers):
        """Test historical data with invalid date range."""
        async with AsyncClient(app=app, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/data/historical",
                json={
                    "symbol": "AAPL",
                    "start_date": datetime.now().isoformat(),
                    "end_date": (datetime.now() - timedelta(days=30)).isoformat(),  # End before start
                    "bar_size": "1 day",
                    "data_type": "TRADES"
                },
                headers=auth_headers
            )
        
        assert response.status_code == 422  # Validation error
    
    @pytest.mark.asyncio
    async def test_bulk_historical_data_success(self, auth_headers, mock_historical_bars):
        """Test successful bulk historical data retrieval."""
        bulk_results = {
            "AAPL": mock_historical_bars,
            "GOOGL": mock_historical_bars,
            "MSFT": mock_historical_bars
        }
        
        with patch.object(historical_data_service, 'bulk_fetch_historical_data', return_value=bulk_results):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/data/historical/bulk",
                    json={
                        "symbols": ["AAPL", "GOOGL", "MSFT"],
                        "start_date": (datetime.now() - timedelta(days=30)).isoformat(),
                        "end_date": datetime.now().isoformat(),
                        "bar_size": "1 day",
                        "data_type": "TRADES",
                        "max_concurrent": 3
                    },
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert len(data["successful_symbols"]) == 3
        assert len(data["failed_symbols"]) == 0
        assert data["total_bars"] == 6  # 2 bars per symbol * 3 symbols
    
    @pytest.mark.asyncio
    async def test_get_data_range_success(self, auth_headers):
        """Test successful data range retrieval."""
        mock_range = Mock()
        mock_range.start_date = datetime.now() - timedelta(days=365)
        mock_range.end_date = datetime.now()
        mock_range.bar_count = 365
        mock_range.gaps = []
        
        with patch.object(historical_data_service, 'get_available_data_range', return_value=mock_range):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/data/range",
                    json={
                        "symbol": "AAPL",
                        "bar_size": "1 day",
                        "data_type": "TRADES"
                    },
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert data["symbol"] == "AAPL"
        assert data["total_bars"] == 365


class TestLiveDataEndpoints:
    """Test suite for live data endpoints."""
    
    @pytest.fixture
    def auth_headers(self):
        """Mock authentication headers."""
        return {"Authorization": "Bearer mock_token"}
    
    @pytest.fixture
    def mock_quote_data(self):
        """Mock quote data."""
        return QuoteData(
            symbol="AAPL",
            bid_price="154.50",
            ask_price="154.55",
            bid_size=100,
            ask_size=200,
            last_price="154.52",
            last_size=50,
            volume=1000000,
            timestamp=datetime.now()
        )
    
    @pytest.mark.asyncio
    async def test_subscribe_to_live_data_success(self, auth_headers):
        """Test successful live data subscription."""
        with patch.object(live_data_service, 'start', return_value=None):
            with patch.object(live_data_service, 'subscribe_to_symbol', return_value="sub_123"):
                live_data_service.is_running = True
                
                async with AsyncClient(app=app, base_url="http://test") as client:
                    response = await client.post(
                        "/api/v1/data/subscribe",
                        json={
                            "symbols": ["AAPL", "GOOGL"],
                            "data_types": ["quotes"]
                        },
                        headers=auth_headers
                    )
        
        assert response.status_code == 200
        data = response.json()
        assert len(data["subscribed_symbols"]) == 2
        assert len(data["failed_symbols"]) == 0
        assert "subscription_id" in data
        assert "websocket_url" in data
    
    @pytest.mark.asyncio
    async def test_unsubscribe_from_live_data_success(self, auth_headers):
        """Test successful live data unsubscription."""
        with patch.object(live_data_service, 'unsubscribe', return_value=True):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.delete(
                    "/api/v1/data/subscribe/test_sub_id",
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
    
    @pytest.mark.asyncio
    async def test_unsubscribe_nonexistent_subscription(self, auth_headers):
        """Test unsubscribing from non-existent subscription."""
        with patch.object(live_data_service, 'unsubscribe', return_value=False):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.delete(
                    "/api/v1/data/subscribe/nonexistent_id",
                    headers=auth_headers
                )
        
        assert response.status_code == 404
    
    @pytest.mark.asyncio
    async def test_get_live_subscriptions_success(self, auth_headers):
        """Test getting active live subscriptions."""
        mock_subscriptions = [
            Mock(
                subscription_id="sub_1",
                symbol="AAPL",
                subscription_type=Mock(value="quotes"),
                is_active=True,
                created_at=datetime.now(),
                last_update=datetime.now()
            )
        ]
        
        with patch.object(live_data_service, 'get_active_subscriptions', return_value=mock_subscriptions):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/data/live/subscriptions",
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["subscription_id"] == "sub_1"
        assert data[0]["symbol"] == "AAPL"
    
    @pytest.mark.asyncio
    async def test_get_current_quote_success(self, auth_headers, mock_quote_data):
        """Test getting current quote for symbol."""
        with patch.object(live_data_service, 'get_current_quote', return_value=mock_quote_data):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/data/live/quote/AAPL",
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert data["symbol"] == "AAPL"
        assert data["bid_price"] == "154.50"
        assert data["ask_price"] == "154.55"
    
    @pytest.mark.asyncio
    async def test_get_current_quote_not_found(self, auth_headers):
        """Test getting quote for symbol with no data."""
        with patch.object(live_data_service, 'get_current_quote', return_value=None):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/data/live/quote/NONEXISTENT",
                    headers=auth_headers
                )
        
        assert response.status_code == 404


class TestSymbolManagementEndpoints:
    """Test suite for symbol management endpoints."""
    
    @pytest.fixture
    def auth_headers(self):
        """Mock authentication headers."""
        return {"Authorization": "Bearer mock_token"}
    
    @pytest.fixture
    def admin_headers(self):
        """Mock admin authentication headers."""
        return {"Authorization": "Bearer mock_admin_token"}
    
    @pytest.mark.asyncio
    async def test_get_available_symbols_success(self, auth_headers):
        """Test getting available symbols."""
        mock_symbols = [
            {
                "symbol_id": 1,
                "symbol": "AAPL",
                "exchange": "SMART",
                "currency": "USD",
                "security_type": "STK",
                "active": True,
                "created_at": datetime.now().isoformat()
            },
            {
                "symbol_id": 2,
                "symbol": "GOOGL",
                "exchange": "SMART",
                "currency": "USD",
                "security_type": "STK",
                "active": True,
                "created_at": datetime.now().isoformat()
            }
        ]
        
        with patch.object(historical_data_service, 'get_available_symbols', return_value=mock_symbols):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/data/symbols",
                    params={"limit": 10, "offset": 0},
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        assert data[0]["symbol"] == "AAPL"
        assert data[1]["symbol"] == "GOOGL"
    
    @pytest.mark.asyncio
    async def test_get_available_symbols_with_search(self, auth_headers):
        """Test getting available symbols with search filter."""
        mock_symbols = [
            {
                "symbol_id": 1,
                "symbol": "AAPL",
                "exchange": "SMART",
                "currency": "USD",
                "security_type": "STK",
                "active": True,
                "created_at": datetime.now().isoformat()
            }
        ]
        
        with patch.object(historical_data_service, 'get_available_symbols', return_value=mock_symbols):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/data/symbols",
                    params={"search": "AAPL", "limit": 10},
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["symbol"] == "AAPL"
    
    @pytest.mark.asyncio
    async def test_add_symbol_success(self, auth_headers):
        """Test adding a new symbol."""
        with patch.object(historical_data_service, 'add_symbol', return_value=True):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/data/symbols",
                    json={
                        "symbol": "TSLA",
                        "exchange": "SMART",
                        "currency": "USD",
                        "security_type": "STK"
                    },
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "TSLA" in data["message"]
    
    @pytest.mark.asyncio
    async def test_add_symbol_already_exists(self, auth_headers):
        """Test adding a symbol that already exists."""
        with patch.object(historical_data_service, 'add_symbol', return_value=False):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/data/symbols",
                    json={
                        "symbol": "AAPL",
                        "exchange": "SMART",
                        "currency": "USD",
                        "security_type": "STK"
                    },
                    headers=auth_headers
                )
        
        assert response.status_code == 409
    
    @pytest.mark.asyncio
    async def test_add_symbol_missing_symbol(self, auth_headers):
        """Test adding symbol without required symbol field."""
        async with AsyncClient(app=app, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/data/symbols",
                json={
                    "exchange": "SMART",
                    "currency": "USD",
                    "security_type": "STK"
                },
                headers=auth_headers
            )
        
        assert response.status_code == 400
    
    @pytest.mark.asyncio
    async def test_update_symbol_success(self, auth_headers):
        """Test updating symbol metadata."""
        with patch.object(historical_data_service, 'update_symbol', return_value=True):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.put(
                    "/api/v1/data/symbols/1",
                    json={
                        "exchange": "NYSE",
                        "active": True
                    },
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
    
    @pytest.mark.asyncio
    async def test_update_symbol_not_found(self, auth_headers):
        """Test updating non-existent symbol."""
        with patch.object(historical_data_service, 'update_symbol', return_value=False):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.put(
                    "/api/v1/data/symbols/999",
                    json={
                        "exchange": "NYSE"
                    },
                    headers=auth_headers
                )
        
        assert response.status_code == 404
    
    @pytest.mark.asyncio
    async def test_delete_symbol_success(self, admin_headers):
        """Test deleting a symbol."""
        with patch.object(historical_data_service, 'delete_symbol', return_value=True):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.delete(
                    "/api/v1/data/symbols/1",
                    headers=admin_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
    
    @pytest.mark.asyncio
    async def test_delete_symbol_not_found(self, admin_headers):
        """Test deleting non-existent symbol."""
        with patch.object(historical_data_service, 'delete_symbol', return_value=False):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.delete(
                    "/api/v1/data/symbols/999",
                    headers=admin_headers
                )
        
        assert response.status_code == 404


class TestDataServiceHealth:
    """Test suite for data service health endpoints."""
    
    @pytest.mark.asyncio
    async def test_data_service_health_success(self):
        """Test data service health check."""
        with patch('services.core.ibkr_client.ibkr_client') as mock_ibkr:
            with patch('services.core.cache_manager.cache_manager') as mock_cache:
                mock_ibkr.health_check.return_value = True
                mock_cache.health_check.return_value = True
                live_data_service.is_running = True
                
                async with AsyncClient(app=app, base_url="http://test") as client:
                    response = await client.get("/api/v1/data/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["historical_data_service"] is True
        assert data["live_data_service"] is True


class TestCacheManagementEndpoints:
    """Test suite for cache management endpoints."""
    
    @pytest.fixture
    def auth_headers(self):
        """Mock authentication headers."""
        return {"Authorization": "Bearer mock_token"}
    
    @pytest.fixture
    def admin_headers(self):
        """Mock admin authentication headers."""
        return {"Authorization": "Bearer mock_admin_token"}
    
    @pytest.mark.asyncio
    async def test_clear_symbol_cache_success(self, auth_headers):
        """Test clearing cache for specific symbol."""
        with patch('services.core.cache_manager.cache_manager') as mock_cache:
            mock_cache.clear_pattern.return_value = 5
            
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.delete(
                    "/api/v1/data/cache/AAPL",
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "5" in data["message"]
    
    @pytest.mark.asyncio
    async def test_clear_all_cache_success(self, admin_headers):
        """Test clearing all cache."""
        with patch('services.core.cache_manager.cache_manager') as mock_cache:
            mock_cache.clear_pattern.return_value = 100
            
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.delete(
                    "/api/v1/data/cache",
                    headers=admin_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "100" in data["message"]


# Integration Tests
class TestDataEndpointsIntegration:
    """Integration tests for data endpoints."""
    
    @pytest.mark.asyncio
    async def test_full_data_workflow(self):
        """Test complete data workflow: add symbol, get historical data, subscribe to live data."""
        auth_headers = {"Authorization": "Bearer mock_token"}
        
        # Mock all services
        with patch.object(historical_data_service, 'add_symbol', return_value=True):
            with patch.object(historical_data_service, 'fetch_historical_bars', return_value=[]):
                with patch.object(live_data_service, 'subscribe_to_symbol', return_value="sub_123"):
                    live_data_service.is_running = True
                    
                    async with AsyncClient(app=app, base_url="http://test") as client:
                        # 1. Add symbol
                        add_response = await client.post(
                            "/api/v1/data/symbols",
                            json={"symbol": "TEST", "exchange": "SMART"},
                            headers=auth_headers
                        )
                        assert add_response.status_code == 200
                        
                        # 2. Get historical data
                        hist_response = await client.post(
                            "/api/v1/data/historical",
                            json={
                                "symbol": "TEST",
                                "start_date": (datetime.now() - timedelta(days=30)).isoformat(),
                                "end_date": datetime.now().isoformat(),
                                "bar_size": "1 day",
                                "data_type": "TRADES"
                            },
                            headers=auth_headers
                        )
                        assert hist_response.status_code == 200
                        
                        # 3. Subscribe to live data
                        sub_response = await client.post(
                            "/api/v1/data/subscribe",
                            json={"symbols": ["TEST"]},
                            headers=auth_headers
                        )
                        assert sub_response.status_code == 200


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
