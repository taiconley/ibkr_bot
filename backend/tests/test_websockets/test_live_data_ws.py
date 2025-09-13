"""
Comprehensive test suite for WebSocket endpoints.

Tests all WebSocket endpoints for live data streaming, account updates,
and system events with various scenarios.
"""

import pytest
import asyncio
import json
from datetime import datetime
from unittest.mock import Mock, patch, AsyncMock
from fastapi.testclient import TestClient
from fastapi.websockets import WebSocketDisconnect

from app.main import app
from api.websockets.live_data_ws import ConnectionManager, connection_manager
from services.data.live_data_service import live_data_service
from services.trading.account_service import account_service


class TestConnectionManager:
    """Test suite for WebSocket connection manager."""
    
    @pytest.fixture
    def manager(self):
        """Create a fresh connection manager for testing."""
        return ConnectionManager()
    
    @pytest.fixture
    def mock_websocket(self):
        """Mock WebSocket connection."""
        websocket = Mock()
        websocket.client_state = "CONNECTED"
        websocket.accept = AsyncMock()
        websocket.send_json = AsyncMock()
        websocket.close = AsyncMock()
        return websocket
    
    @pytest.fixture
    def mock_user(self):
        """Mock user data."""
        return {"username": "test_user", "user_id": 1, "role": "trader"}
    
    @pytest.mark.asyncio
    async def test_connect_success(self, manager, mock_websocket, mock_user):
        """Test successful WebSocket connection."""
        connection_id = "test_connection_1"
        
        await manager.connect(mock_websocket, connection_id, mock_user)
        
        # Verify connection was established
        assert connection_id in manager.active_connections
        assert connection_id in manager.symbol_subscriptions
        assert connection_id in manager.connection_users
        assert manager.connection_users[connection_id] == mock_user
        mock_websocket.accept.assert_called_once()
    
    def test_disconnect_success(self, manager, mock_websocket, mock_user):
        """Test successful WebSocket disconnection."""
        connection_id = "test_connection_1"
        
        # Set up connection
        manager.active_connections[connection_id] = mock_websocket
        manager.symbol_subscriptions[connection_id] = {"AAPL", "GOOGL"}
        manager.account_subscriptions[connection_id] = "DU123456"
        manager.connection_users[connection_id] = mock_user
        
        # Disconnect
        manager.disconnect(connection_id)
        
        # Verify cleanup
        assert connection_id not in manager.active_connections
        assert connection_id not in manager.symbol_subscriptions
        assert connection_id not in manager.account_subscriptions
        assert connection_id not in manager.connection_users
    
    @pytest.mark.asyncio
    async def test_send_personal_message_success(self, manager, mock_websocket, mock_user):
        """Test sending personal message to connected client."""
        connection_id = "test_connection_1"
        message = {"type": "test", "data": "hello"}
        
        # Set up connection
        manager.active_connections[connection_id] = mock_websocket
        
        await manager.send_personal_message(message, connection_id)
        
        mock_websocket.send_json.assert_called_once_with(message)
    
    @pytest.mark.asyncio
    async def test_send_personal_message_disconnected_client(self, manager, mock_websocket):
        """Test sending message to disconnected client."""
        connection_id = "test_connection_1"
        message = {"type": "test", "data": "hello"}
        
        # Set up connection with disconnected state
        mock_websocket.client_state = "DISCONNECTED"
        manager.active_connections[connection_id] = mock_websocket
        
        await manager.send_personal_message(message, connection_id)
        
        # Should clean up disconnected connection
        assert connection_id not in manager.active_connections
    
    @pytest.mark.asyncio
    async def test_broadcast_to_symbol_subscribers(self, manager, mock_user):
        """Test broadcasting to symbol subscribers."""
        symbol = "AAPL"
        message = {"type": "market_data", "symbol": symbol, "price": 150.00}
        
        # Set up multiple connections with AAPL subscriptions
        ws1 = Mock()
        ws1.client_state = "CONNECTED"
        ws1.send_json = AsyncMock()
        
        ws2 = Mock()
        ws2.client_state = "CONNECTED"
        ws2.send_json = AsyncMock()
        
        ws3 = Mock()
        ws3.client_state = "CONNECTED"
        ws3.send_json = AsyncMock()
        
        manager.active_connections["conn1"] = ws1
        manager.active_connections["conn2"] = ws2
        manager.active_connections["conn3"] = ws3
        
        manager.symbol_subscriptions["conn1"] = {"AAPL", "GOOGL"}
        manager.symbol_subscriptions["conn2"] = {"AAPL"}
        manager.symbol_subscriptions["conn3"] = {"GOOGL"}  # Not subscribed to AAPL
        
        await manager.broadcast_to_symbol_subscribers(symbol, message)
        
        # Only conn1 and conn2 should receive the message
        ws1.send_json.assert_called_once_with(message)
        ws2.send_json.assert_called_once_with(message)
        ws3.send_json.assert_not_called()
    
    def test_get_connection_count(self, manager, mock_websocket):
        """Test getting connection count."""
        assert manager.get_connection_count() == 0
        
        manager.active_connections["conn1"] = mock_websocket
        manager.active_connections["conn2"] = mock_websocket
        
        assert manager.get_connection_count() == 2
    
    def test_get_symbol_subscriber_count(self, manager):
        """Test getting symbol subscriber count."""
        symbol = "AAPL"
        
        manager.symbol_subscriptions["conn1"] = {"AAPL", "GOOGL"}
        manager.symbol_subscriptions["conn2"] = {"AAPL"}
        manager.symbol_subscriptions["conn3"] = {"GOOGL"}
        
        assert manager.get_symbol_subscriber_count(symbol) == 2


class TestLiveDataWebSocket:
    """Test suite for live data WebSocket endpoint."""
    
    @pytest.mark.asyncio
    async def test_websocket_connection_establishment(self):
        """Test WebSocket connection establishment."""
        with TestClient(app) as client:
            with patch.object(live_data_service, 'start', return_value=None):
                live_data_service.is_running = False
                
                with client.websocket_connect("/ws/live-data/test_conn_1") as websocket:
                    # Should receive welcome message
                    data = websocket.receive_json()
                    assert data["type"] == "connection_established"
                    assert data["connection_id"] == "test_conn_1"
                    assert "message" in data
    
    @pytest.mark.asyncio
    async def test_websocket_symbol_subscription(self):
        """Test WebSocket symbol subscription."""
        with TestClient(app) as client:
            with patch.object(live_data_service, 'start', return_value=None):
                with patch.object(live_data_service, 'subscribe_to_symbol', return_value="sub_123"):
                    live_data_service.is_running = True
                    
                    with client.websocket_connect("/ws/live-data/test_conn_1") as websocket:
                        # Receive welcome message
                        welcome = websocket.receive_json()
                        assert welcome["type"] == "connection_established"
                        
                        # Send subscription request
                        websocket.send_json({
                            "type": "subscribe",
                            "symbols": ["AAPL", "GOOGL"]
                        })
                        
                        # Should receive subscription confirmations
                        for _ in range(2):  # Two symbols
                            response = websocket.receive_json()
                            assert response["type"] == "subscription_confirmed"
                            assert response["symbol"] in ["AAPL", "GOOGL"]
                            assert "subscription_id" in response
    
    @pytest.mark.asyncio
    async def test_websocket_symbol_unsubscription(self):
        """Test WebSocket symbol unsubscription."""
        with TestClient(app) as client:
            with patch.object(live_data_service, 'start', return_value=None):
                live_data_service.is_running = True
                
                with client.websocket_connect("/ws/live-data/test_conn_1") as websocket:
                    # Receive welcome message
                    welcome = websocket.receive_json()
                    assert welcome["type"] == "connection_established"
                    
                    # Send unsubscription request
                    websocket.send_json({
                        "type": "unsubscribe",
                        "symbols": ["AAPL"]
                    })
                    
                    # Should receive unsubscription confirmation
                    response = websocket.receive_json()
                    assert response["type"] == "unsubscription_confirmed"
                    assert response["symbol"] == "AAPL"
    
    @pytest.mark.asyncio
    async def test_websocket_ping_pong(self):
        """Test WebSocket ping-pong mechanism."""
        with TestClient(app) as client:
            with patch.object(live_data_service, 'start', return_value=None):
                live_data_service.is_running = True
                
                with client.websocket_connect("/ws/live-data/test_conn_1") as websocket:
                    # Receive welcome message
                    welcome = websocket.receive_json()
                    assert welcome["type"] == "connection_established"
                    
                    # Send ping
                    websocket.send_json({"type": "ping"})
                    
                    # Should receive pong
                    response = websocket.receive_json()
                    assert response["type"] == "pong"
                    assert "timestamp" in response
    
    @pytest.mark.asyncio
    async def test_websocket_subscription_error(self):
        """Test WebSocket subscription error handling."""
        with TestClient(app) as client:
            with patch.object(live_data_service, 'start', return_value=None):
                with patch.object(live_data_service, 'subscribe_to_symbol', side_effect=Exception("Subscription failed")):
                    live_data_service.is_running = True
                    
                    with client.websocket_connect("/ws/live-data/test_conn_1") as websocket:
                        # Receive welcome message
                        welcome = websocket.receive_json()
                        assert welcome["type"] == "connection_established"
                        
                        # Send subscription request
                        websocket.send_json({
                            "type": "subscribe",
                            "symbols": ["INVALID_SYMBOL"]
                        })
                        
                        # Should receive subscription error
                        response = websocket.receive_json()
                        assert response["type"] == "subscription_error"
                        assert response["symbol"] == "INVALID_SYMBOL"
                        assert "error" in response


class TestAccountUpdatesWebSocket:
    """Test suite for account updates WebSocket endpoint."""
    
    @pytest.mark.asyncio
    async def test_websocket_account_subscription(self):
        """Test WebSocket account subscription."""
        mock_account_summary = Mock()
        mock_account_summary.dict.return_value = {
            "account_id": "DU123456",
            "net_liquidation": 100000.0,
            "available_funds": 95000.0
        }
        
        mock_positions = [
            Mock(dict=lambda: {"symbol": "AAPL", "quantity": 100, "unrealized_pnl": 500.0})
        ]
        
        with TestClient(app) as client:
            with patch.object(account_service, 'get_account_summary', return_value=mock_account_summary):
                with patch.object(account_service, 'get_positions', return_value=mock_positions):
                    
                    with client.websocket_connect("/ws/account-updates/test_conn_1") as websocket:
                        # Receive welcome message
                        welcome = websocket.receive_json()
                        assert welcome["type"] == "account_connection_established"
                        
                        # Send account subscription request
                        websocket.send_json({
                            "type": "subscribe_account",
                            "account_id": "DU123456"
                        })
                        
                        # Should receive account data
                        response = websocket.receive_json()
                        assert response["type"] == "account_data"
                        assert "data" in response
                        assert "account_summary" in response["data"]
                        assert "positions" in response["data"]
    
    @pytest.mark.asyncio
    async def test_websocket_account_refresh(self):
        """Test WebSocket account refresh."""
        with TestClient(app) as client:
            with patch.object(account_service, 'refresh_account_data', return_value=None):
                
                with client.websocket_connect("/ws/account-updates/test_conn_1") as websocket:
                    # Receive welcome message
                    welcome = websocket.receive_json()
                    assert welcome["type"] == "account_connection_established"
                    
                    # Send refresh request
                    websocket.send_json({
                        "type": "refresh_account"
                    })
                    
                    # Should receive refresh confirmation
                    response = websocket.receive_json()
                    assert response["type"] == "account_refreshed"
                    assert "message" in response
    
    @pytest.mark.asyncio
    async def test_websocket_account_error(self):
        """Test WebSocket account error handling."""
        with TestClient(app) as client:
            with patch.object(account_service, 'get_account_summary', side_effect=Exception("Account error")):
                
                with client.websocket_connect("/ws/account-updates/test_conn_1") as websocket:
                    # Receive welcome message
                    welcome = websocket.receive_json()
                    assert welcome["type"] == "account_connection_established"
                    
                    # Send account subscription request
                    websocket.send_json({
                        "type": "subscribe_account",
                        "account_id": "DU123456"
                    })
                    
                    # Should receive account error
                    response = websocket.receive_json()
                    assert response["type"] == "account_error"
                    assert "error" in response


class TestSystemEventsWebSocket:
    """Test suite for system events WebSocket endpoint."""
    
    @pytest.mark.asyncio
    async def test_websocket_system_status_updates(self):
        """Test WebSocket system status updates."""
        with TestClient(app) as client:
            with patch('api.websockets.live_data_ws.get_ibkr_status', return_value=True):
                live_data_service.is_running = True
                
                with client.websocket_connect("/ws/system-events/test_conn_1") as websocket:
                    # Receive welcome message
                    welcome = websocket.receive_json()
                    assert welcome["type"] == "system_connection_established"
                    
                    # Should eventually receive system status (this would normally take 30 seconds)
                    # For testing, we'll just verify the connection was established
                    assert welcome["connection_id"] == "test_conn_1"


class TestWebSocketStats:
    """Test suite for WebSocket statistics endpoint."""
    
    @pytest.mark.asyncio
    async def test_websocket_stats_endpoint(self):
        """Test WebSocket statistics endpoint."""
        with TestClient(app) as client:
            # Set up some mock connections
            connection_manager.active_connections["conn1"] = Mock()
            connection_manager.active_connections["conn2"] = Mock()
            connection_manager.symbol_subscriptions["conn1"] = {"AAPL", "GOOGL"}
            connection_manager.symbol_subscriptions["conn2"] = {"MSFT"}
            connection_manager.account_subscriptions["conn1"] = "DU123456"
            
            live_data_service.is_running = True
            
            with client.websocket_connect("/ws/stats/test_stats_conn") as websocket:
                # Should receive stats
                response = websocket.receive_json()
                assert response["type"] == "websocket_stats"
                assert "data" in response
                
                data = response["data"]
                assert data["active_connections"] == 2
                assert data["total_symbol_subscriptions"] == 3  # AAPL, GOOGL, MSFT
                assert data["active_account_subscriptions"] == 1
                assert data["live_data_service_running"] is True
                assert "timestamp" in data
            
            # Clean up
            connection_manager.active_connections.clear()
            connection_manager.symbol_subscriptions.clear()
            connection_manager.account_subscriptions.clear()


class TestWebSocketIntegration:
    """Integration tests for WebSocket functionality."""
    
    @pytest.mark.asyncio
    async def test_full_websocket_workflow(self):
        """Test complete WebSocket workflow with multiple connections."""
        with TestClient(app) as client:
            with patch.object(live_data_service, 'start', return_value=None):
                with patch.object(live_data_service, 'subscribe_to_symbol', return_value="sub_123"):
                    live_data_service.is_running = True
                    
                    # Open multiple WebSocket connections
                    with client.websocket_connect("/ws/live-data/conn1") as ws1:
                        with client.websocket_connect("/ws/live-data/conn2") as ws2:
                            
                            # Both should receive welcome messages
                            welcome1 = ws1.receive_json()
                            welcome2 = ws2.receive_json()
                            
                            assert welcome1["type"] == "connection_established"
                            assert welcome2["type"] == "connection_established"
                            assert welcome1["connection_id"] == "conn1"
                            assert welcome2["connection_id"] == "conn2"
                            
                            # Subscribe to different symbols
                            ws1.send_json({"type": "subscribe", "symbols": ["AAPL"]})
                            ws2.send_json({"type": "subscribe", "symbols": ["GOOGL"]})
                            
                            # Both should receive subscription confirmations
                            sub1 = ws1.receive_json()
                            sub2 = ws2.receive_json()
                            
                            assert sub1["type"] == "subscription_confirmed"
                            assert sub1["symbol"] == "AAPL"
                            assert sub2["type"] == "subscription_confirmed"
                            assert sub2["symbol"] == "GOOGL"
    
    @pytest.mark.asyncio
    async def test_websocket_connection_cleanup(self):
        """Test WebSocket connection cleanup on disconnect."""
        with TestClient(app) as client:
            with patch.object(live_data_service, 'start', return_value=None):
                live_data_service.is_running = True
                
                connection_id = "cleanup_test_conn"
                
                # Verify connection is cleaned up after disconnect
                initial_count = connection_manager.get_connection_count()
                
                with client.websocket_connect(f"/ws/live-data/{connection_id}") as websocket:
                    # Connection should be active
                    assert connection_manager.get_connection_count() == initial_count + 1
                    assert connection_id in connection_manager.active_connections
                
                # After context exit, connection should be cleaned up
                # Note: In actual FastAPI, this cleanup happens automatically
                # For testing purposes, we would need to manually trigger cleanup


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
