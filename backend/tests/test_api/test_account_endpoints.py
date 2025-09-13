"""
Comprehensive test suite for Account Management API endpoints.

Tests all account-related endpoints including account summary, positions,
orders, cash balances, and portfolio value with various scenarios.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch, AsyncMock
from fastapi.testclient import TestClient
from httpx import AsyncClient

from app.main import app
from services.trading.account_service import account_service
from api.v1.models.trading_models import (
    AccountSummary, Position, Order, CashBalance, PortfolioValue,
    OrderSide, OrderType, OrderStatus
)


class TestAccountSummaryEndpoints:
    """Test suite for account summary endpoints."""
    
    @pytest.fixture
    def auth_headers(self):
        """Mock authentication headers."""
        return {"Authorization": "Bearer mock_token"}
    
    @pytest.fixture
    def mock_account_summary(self):
        """Mock account summary data."""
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
    
    @pytest.mark.asyncio
    async def test_get_account_summary_success(self, auth_headers, mock_account_summary):
        """Test successful account summary retrieval."""
        with patch.object(account_service, 'get_account_summary', return_value=mock_account_summary):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/account/summary",
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert data["account_id"] == "DU123456"
        assert data["account_type"] == "PAPER"
        assert float(data["net_liquidation"]) == 100000.00
        assert float(data["available_funds"]) == 95000.00
        assert data["day_trades_remaining"] == 3
    
    @pytest.mark.asyncio
    async def test_get_account_summary_with_account_id(self, auth_headers, mock_account_summary):
        """Test account summary retrieval with specific account ID."""
        with patch.object(account_service, 'get_account_summary', return_value=mock_account_summary):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/account/summary",
                    params={"account_id": "DU123456"},
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert data["account_id"] == "DU123456"
    
    @pytest.mark.asyncio
    async def test_get_account_summary_not_available(self, auth_headers):
        """Test account summary when not available."""
        with patch.object(account_service, 'get_account_summary', return_value=None):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/account/summary",
                    headers=auth_headers
                )
        
        assert response.status_code == 404
    
    @pytest.mark.asyncio
    async def test_get_account_summary_connection_error(self, auth_headers):
        """Test account summary with connection error."""
        with patch.object(account_service, 'get_account_summary', side_effect=ConnectionError("Service unavailable")):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/account/summary",
                    headers=auth_headers
                )
        
        assert response.status_code == 503
    
    @pytest.mark.asyncio
    async def test_get_account_summary_with_cache_control(self, auth_headers, mock_account_summary):
        """Test account summary with cache control parameters."""
        with patch.object(account_service, 'get_account_summary', return_value=mock_account_summary):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/account/summary",
                    params={"use_cache": False, "force_refresh": True},
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        # Verify that the service was called with correct parameters
        account_service.get_account_summary.assert_called_once_with(
            account_id=None,
            use_cache=False,
            force_refresh=True
        )


class TestPositionsEndpoints:
    """Test suite for positions endpoints."""
    
    @pytest.fixture
    def auth_headers(self):
        """Mock authentication headers."""
        return {"Authorization": "Bearer mock_token"}
    
    @pytest.fixture
    def mock_positions(self):
        """Mock positions data."""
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
    
    @pytest.mark.asyncio
    async def test_get_positions_success(self, auth_headers, mock_positions):
        """Test successful positions retrieval."""
        with patch.object(account_service, 'get_positions', return_value=mock_positions):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/account/positions",
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        assert data[0]["symbol"] == "AAPL"
        assert data[0]["quantity"] == 100
        assert float(data[0]["unrealized_pnl"]) == 525.00
        assert data[1]["symbol"] == "GOOGL"
        assert data[1]["quantity"] == 50
    
    @pytest.mark.asyncio
    async def test_get_positions_with_symbol_filter(self, auth_headers, mock_positions):
        """Test positions retrieval with symbol filter."""
        filtered_positions = [pos for pos in mock_positions if pos.symbol == "AAPL"]
        
        with patch.object(account_service, 'get_positions', return_value=mock_positions):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/account/positions",
                    params={"symbol": "AAPL"},
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["symbol"] == "AAPL"
    
    @pytest.mark.asyncio
    async def test_get_positions_empty(self, auth_headers):
        """Test positions retrieval with no positions."""
        with patch.object(account_service, 'get_positions', return_value=[]):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/account/positions",
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 0


class TestOrdersEndpoints:
    """Test suite for orders endpoints."""
    
    @pytest.fixture
    def auth_headers(self):
        """Mock authentication headers."""
        return {"Authorization": "Bearer mock_token"}
    
    @pytest.fixture
    def mock_orders(self):
        """Mock orders data."""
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
    
    @pytest.mark.asyncio
    async def test_get_orders_success(self, auth_headers, mock_orders):
        """Test successful orders retrieval."""
        with patch.object(account_service, 'get_orders', return_value=mock_orders):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/account/orders",
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        assert data[0]["order_id"] == 12345
        assert data[0]["symbol"] == "AAPL"
        assert data[0]["side"] == "BUY"
        assert data[0]["status"] == "FILLED"
    
    @pytest.mark.asyncio
    async def test_get_orders_with_pagination(self, auth_headers, mock_orders):
        """Test orders retrieval with pagination."""
        with patch.object(account_service, 'get_orders', return_value=mock_orders[:1]):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/account/orders",
                    params={"limit": 1, "offset": 0},
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        
        # Verify service was called with correct parameters
        account_service.get_orders.assert_called_once_with(
            account_id=None,
            limit=1,
            offset=0
        )
    
    @pytest.mark.asyncio
    async def test_get_orders_with_filters(self, auth_headers, mock_orders):
        """Test orders retrieval with symbol and status filters."""
        with patch.object(account_service, 'get_orders', return_value=mock_orders):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/account/orders",
                    params={"symbol": "AAPL", "status": "FILLED"},
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        # Should be filtered to only AAPL orders with FILLED status
        assert all(order["symbol"] == "AAPL" and order["status"] == "FILLED" for order in data)


class TestCashBalancesEndpoints:
    """Test suite for cash balances endpoints."""
    
    @pytest.fixture
    def auth_headers(self):
        """Mock authentication headers."""
        return {"Authorization": "Bearer mock_token"}
    
    @pytest.fixture
    def mock_cash_balances(self):
        """Mock cash balances data."""
        return [
            CashBalance(
                currency="USD",
                cash_balance=Decimal("95000.00"),
                settled_cash=Decimal("90000.00"),
                unsettled_cash=Decimal("5000.00"),
                last_updated=datetime.now()
            ),
            CashBalance(
                currency="EUR",
                cash_balance=Decimal("10000.00"),
                settled_cash=Decimal("10000.00"),
                unsettled_cash=Decimal("0.00"),
                last_updated=datetime.now()
            )
        ]
    
    @pytest.mark.asyncio
    async def test_get_cash_balances_success(self, auth_headers, mock_cash_balances):
        """Test successful cash balances retrieval."""
        with patch.object(account_service, 'get_cash_balances', return_value=mock_cash_balances):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/account/cash-balances",
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        assert data[0]["currency"] == "USD"
        assert float(data[0]["cash_balance"]) == 95000.00
        assert data[1]["currency"] == "EUR"
    
    @pytest.mark.asyncio
    async def test_get_cash_balances_with_currency_filter(self, auth_headers, mock_cash_balances):
        """Test cash balances retrieval with currency filter."""
        with patch.object(account_service, 'get_cash_balances', return_value=mock_cash_balances):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/account/cash-balances",
                    params={"currency": "USD"},
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["currency"] == "USD"


class TestPortfolioValueEndpoints:
    """Test suite for portfolio value endpoints."""
    
    @pytest.fixture
    def auth_headers(self):
        """Mock authentication headers."""
        return {"Authorization": "Bearer mock_token"}
    
    @pytest.fixture
    def mock_portfolio_value(self):
        """Mock portfolio value data."""
        return PortfolioValue(
            total_value=Decimal("131020.00"),
            cash_value=Decimal("95000.00"),
            position_value=Decimal("36020.00"),
            unrealized_pnl=Decimal("707.50"),
            realized_pnl=Decimal("0.00"),
            currency="USD",
            position_count=2,
            last_updated=datetime.now(),
            details={
                "by_currency": {"USD": 131020.00},
                "by_asset_class": {"stocks": 36020.00, "cash": 95000.00}
            }
        )
    
    @pytest.mark.asyncio
    async def test_get_portfolio_value_success(self, auth_headers, mock_portfolio_value):
        """Test successful portfolio value retrieval."""
        with patch.object(account_service, 'get_portfolio_value', return_value=mock_portfolio_value):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/account/portfolio-value",
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert float(data["total_value"]) == 131020.00
        assert float(data["cash_value"]) == 95000.00
        assert float(data["position_value"]) == 36020.00
        assert data["position_count"] == 2
        assert data["currency"] == "USD"
    
    @pytest.mark.asyncio
    async def test_get_portfolio_value_with_details(self, auth_headers, mock_portfolio_value):
        """Test portfolio value retrieval with detailed breakdown."""
        with patch.object(account_service, 'get_portfolio_value', return_value=mock_portfolio_value):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/account/portfolio-value",
                    params={"include_details": True},
                    headers=auth_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert "details" in data
        assert "by_currency" in data["details"]
        assert "by_asset_class" in data["details"]
        
        # Verify service was called with correct parameters
        account_service.get_portfolio_value.assert_called_once_with(
            account_id=None,
            include_details=True
        )
    
    @pytest.mark.asyncio
    async def test_get_portfolio_value_not_available(self, auth_headers):
        """Test portfolio value when not available."""
        with patch.object(account_service, 'get_portfolio_value', return_value=None):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/account/portfolio-value",
                    headers=auth_headers
                )
        
        assert response.status_code == 404


class TestAccountManagementEndpoints:
    """Test suite for account management endpoints."""
    
    @pytest.fixture
    def write_headers(self):
        """Mock write permission headers."""
        return {"Authorization": "Bearer mock_write_token"}
    
    @pytest.mark.asyncio
    async def test_refresh_account_data_success(self, write_headers):
        """Test successful account data refresh."""
        with patch.object(account_service, 'refresh_account_data', return_value=None):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/account/refresh",
                    headers=write_headers
                )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "refreshed" in data["message"]
    
    @pytest.mark.asyncio
    async def test_refresh_account_data_with_account_id(self, write_headers):
        """Test account data refresh with specific account ID."""
        with patch.object(account_service, 'refresh_account_data', return_value=None):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/account/refresh",
                    params={"account_id": "DU123456"},
                    headers=write_headers
                )
        
        assert response.status_code == 200
        # Verify service was called with correct account ID
        account_service.refresh_account_data.assert_called_once_with(account_id="DU123456")
    
    @pytest.mark.asyncio
    async def test_refresh_account_data_connection_error(self, write_headers):
        """Test account data refresh with connection error."""
        with patch.object(account_service, 'refresh_account_data', side_effect=ConnectionError("Service unavailable")):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/account/refresh",
                    headers=write_headers
                )
        
        assert response.status_code == 503


class TestAccountHealthEndpoints:
    """Test suite for account health endpoints."""
    
    @pytest.mark.asyncio
    async def test_get_account_service_health_success(self):
        """Test successful account service health check."""
        mock_stats = {
            'account_requests': 100,
            'position_requests': 50,
            'cache_hits': 80,
            'cache_misses': 20,
            'errors': 0,
            'start_time': datetime.now() - timedelta(hours=1)
        }
        
        with patch('services.core.ibkr_client.ibkr_client') as mock_ibkr:
            with patch.object(account_service, 'get_stats', return_value=mock_stats):
                mock_ibkr.health_check.return_value = True
                
                async with AsyncClient(app=app, base_url="http://test") as client:
                    response = await client.get("/api/v1/account/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["ibkr_connection"] is True
        assert data["account_service"] is True
        assert data["cache_hit_rate"] == 0.8  # 80 hits / 100 total
        assert "statistics" in data
        assert "uptime_seconds" in data
    
    @pytest.mark.asyncio
    async def test_get_account_service_health_degraded(self):
        """Test account service health check when IBKR is down."""
        mock_stats = {
            'account_requests': 100,
            'cache_hits': 50,
            'cache_misses': 50,
            'errors': 5
        }
        
        with patch('services.core.ibkr_client.ibkr_client') as mock_ibkr:
            with patch.object(account_service, 'get_stats', return_value=mock_stats):
                mock_ibkr.health_check.return_value = False
                
                async with AsyncClient(app=app, base_url="http://test") as client:
                    response = await client.get("/api/v1/account/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "degraded"
        assert data["ibkr_connection"] is False
        assert data["account_service"] is True
    
    @pytest.mark.asyncio
    async def test_get_account_service_health_error(self):
        """Test account service health check with error."""
        with patch.object(account_service, 'get_stats', side_effect=Exception("Service error")):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get("/api/v1/account/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "unhealthy"
        assert "error" in data


# Integration Tests
class TestAccountEndpointsIntegration:
    """Integration tests for account endpoints."""
    
    @pytest.mark.asyncio
    async def test_full_account_workflow(self):
        """Test complete account workflow: get summary, positions, orders, and portfolio value."""
        auth_headers = {"Authorization": "Bearer mock_token"}
        
        # Mock all account services
        mock_account_summary = AccountSummary(
            account_id="DU123456",
            net_liquidation=Decimal("100000.00"),
            available_funds=Decimal("95000.00"),
            buying_power=Decimal("190000.00"),
            last_updated=datetime.now()
        )
        
        mock_positions = [
            Position(
                symbol="AAPL",
                quantity=100,
                avg_cost=Decimal("220.50"),
                market_value=Decimal("22575.00"),
                unrealized_pnl=Decimal("525.00"),
                last_updated=datetime.now()
            )
        ]
        
        mock_orders = [
            Order(
                order_id=12345,
                symbol="AAPL",
                side=OrderSide.BUY,
                order_type=OrderType.LIMIT,
                quantity=100,
                status=OrderStatus.FILLED,
                timestamp=datetime.now()
            )
        ]
        
        mock_portfolio_value = PortfolioValue(
            total_value=Decimal("117575.00"),
            cash_value=Decimal("95000.00"),
            position_value=Decimal("22575.00"),
            position_count=1,
            last_updated=datetime.now()
        )
        
        with patch.object(account_service, 'get_account_summary', return_value=mock_account_summary):
            with patch.object(account_service, 'get_positions', return_value=mock_positions):
                with patch.object(account_service, 'get_orders', return_value=mock_orders):
                    with patch.object(account_service, 'get_portfolio_value', return_value=mock_portfolio_value):
                        
                        async with AsyncClient(app=app, base_url="http://test") as client:
                            # 1. Get account summary
                            summary_response = await client.get(
                                "/api/v1/account/summary",
                                headers=auth_headers
                            )
                            assert summary_response.status_code == 200
                            summary_data = summary_response.json()
                            assert summary_data["account_id"] == "DU123456"
                            
                            # 2. Get positions
                            positions_response = await client.get(
                                "/api/v1/account/positions",
                                headers=auth_headers
                            )
                            assert positions_response.status_code == 200
                            positions_data = positions_response.json()
                            assert len(positions_data) == 1
                            assert positions_data[0]["symbol"] == "AAPL"
                            
                            # 3. Get orders
                            orders_response = await client.get(
                                "/api/v1/account/orders",
                                headers=auth_headers
                            )
                            assert orders_response.status_code == 200
                            orders_data = orders_response.json()
                            assert len(orders_data) == 1
                            assert orders_data[0]["order_id"] == 12345
                            
                            # 4. Get portfolio value
                            portfolio_response = await client.get(
                                "/api/v1/account/portfolio-value",
                                headers=auth_headers
                            )
                            assert portfolio_response.status_code == 200
                            portfolio_data = portfolio_response.json()
                            assert float(portfolio_data["total_value"]) == 117575.00
    
    @pytest.mark.asyncio
    async def test_account_refresh_workflow(self):
        """Test account refresh workflow."""
        write_headers = {"Authorization": "Bearer mock_write_token"}
        
        with patch.object(account_service, 'refresh_account_data', return_value=None):
            async with AsyncClient(app=app, base_url="http://test") as client:
                # Refresh account data
                refresh_response = await client.post(
                    "/api/v1/account/refresh",
                    headers=write_headers
                )
                assert refresh_response.status_code == 200
                
                # Verify refresh was called
                account_service.refresh_account_data.assert_called_once()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
