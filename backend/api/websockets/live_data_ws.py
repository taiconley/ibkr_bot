"""
WebSocket endpoints for live market data streaming.

This module provides WebSocket endpoints for real-time market data
distribution to connected clients including quotes, account updates,
and system events.
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, HTTPException
from fastapi.websockets import WebSocketState
import asyncio
import json
import logging
from datetime import datetime
from typing import Dict, Set, List, Any, Optional
import uuid

from app.dependencies import get_current_user_from_token_ws
from services.data.live_data_service import live_data_service
from services.trading.account_service import account_service
from services.core.event_system import event_dispatcher, MarketDataEvent, AccountUpdateEvent

logger = logging.getLogger(__name__)

router = APIRouter()

# Connection manager for WebSocket clients
class ConnectionManager:
    """Manages WebSocket connections and message broadcasting."""
    
    def __init__(self):
        # Active connections by connection ID
        self.active_connections: Dict[str, WebSocket] = {}
        # Symbol subscriptions by connection ID
        self.symbol_subscriptions: Dict[str, Set[str]] = {}
        # Account subscriptions by connection ID
        self.account_subscriptions: Dict[str, str] = {}  # connection_id -> account_id
        # User info by connection ID
        self.connection_users: Dict[str, Dict[str, Any]] = {}
        
    async def connect(self, websocket: WebSocket, connection_id: str, user: Dict[str, Any]):
        """Accept a WebSocket connection."""
        await websocket.accept()
        self.active_connections[connection_id] = websocket
        self.connection_users[connection_id] = user
        self.symbol_subscriptions[connection_id] = set()
        logger.info(f"WebSocket connection {connection_id} established for user {user.get('username', 'unknown')}")
    
    def disconnect(self, connection_id: str):
        """Remove a WebSocket connection."""
        if connection_id in self.active_connections:
            del self.active_connections[connection_id]
        if connection_id in self.symbol_subscriptions:
            del self.symbol_subscriptions[connection_id]
        if connection_id in self.account_subscriptions:
            del self.account_subscriptions[connection_id]
        if connection_id in self.connection_users:
            del self.connection_users[connection_id]
        logger.info(f"WebSocket connection {connection_id} disconnected")
    
    async def send_personal_message(self, message: dict, connection_id: str):
        """Send a message to a specific connection."""
        if connection_id in self.active_connections:
            websocket = self.active_connections[connection_id]
            try:
                if websocket.client_state == WebSocketState.CONNECTED:
                    await websocket.send_json(message)
                else:
                    self.disconnect(connection_id)
            except Exception as e:
                logger.error(f"Error sending message to {connection_id}: {e}")
                self.disconnect(connection_id)
    
    async def broadcast_to_symbol_subscribers(self, symbol: str, message: dict):
        """Broadcast a message to all connections subscribed to a symbol."""
        disconnected = []
        for connection_id, symbols in self.symbol_subscriptions.items():
            if symbol in symbols:
                try:
                    await self.send_personal_message(message, connection_id)
                except Exception as e:
                    logger.error(f"Error broadcasting to {connection_id}: {e}")
                    disconnected.append(connection_id)
        
        # Clean up disconnected connections
        for connection_id in disconnected:
            self.disconnect(connection_id)
    
    async def broadcast_to_account_subscribers(self, account_id: str, message: dict):
        """Broadcast a message to all connections subscribed to an account."""
        disconnected = []
        for connection_id, subscribed_account in self.account_subscriptions.items():
            if subscribed_account == account_id:
                try:
                    await self.send_personal_message(message, connection_id)
                except Exception as e:
                    logger.error(f"Error broadcasting account update to {connection_id}: {e}")
                    disconnected.append(connection_id)
        
        # Clean up disconnected connections
        for connection_id in disconnected:
            self.disconnect(connection_id)
    
    def get_connection_count(self) -> int:
        """Get total number of active connections."""
        return len(self.active_connections)
    
    def get_symbol_subscriber_count(self, symbol: str) -> int:
        """Get number of connections subscribed to a symbol."""
        return sum(1 for symbols in self.symbol_subscriptions.values() if symbol in symbols)

# Global connection manager
connection_manager = ConnectionManager()


@router.websocket("/live-data/{connection_id}")
async def live_data_websocket(websocket: WebSocket, connection_id: str):
    """
    WebSocket endpoint for live market data streaming.
    
    Handles real-time market data, quotes, and price updates for subscribed symbols.
    """
    user = None
    try:
        # Get user from token (if provided)
        try:
            # For now, create a mock user - in production, implement proper WS auth
            user = {"username": "websocket_user", "user_id": 1, "role": "trader"}
        except Exception as e:
            logger.warning(f"WebSocket auth failed: {e}")
            user = {"username": "anonymous", "user_id": None, "role": "guest"}
        
        await connection_manager.connect(websocket, connection_id, user)
        
        # Send welcome message
        await websocket.send_json({
            "type": "connection_established",
            "connection_id": connection_id,
            "timestamp": datetime.now().isoformat(),
            "message": "WebSocket connection established for live data streaming"
        })
        
        # Start live data service if not running
        if not live_data_service.is_running:
            await live_data_service.start()
        
        while True:
            # Listen for client messages
            data = await websocket.receive_json()
            await handle_websocket_message(connection_id, data)
            
    except WebSocketDisconnect:
        logger.info(f"WebSocket {connection_id} disconnected")
    except Exception as e:
        logger.error(f"WebSocket error for {connection_id}: {e}")
        await websocket.send_json({
            "type": "error",
            "message": str(e),
            "timestamp": datetime.now().isoformat()
        })
    finally:
        connection_manager.disconnect(connection_id)


@router.websocket("/account-updates/{connection_id}")
async def account_updates_websocket(websocket: WebSocket, connection_id: str):
    """
    WebSocket endpoint for real-time account updates.
    
    Handles account summary, positions, orders, and portfolio value updates.
    """
    user = None
    try:
        # Get user from token (if provided)
        try:
            user = {"username": "websocket_user", "user_id": 1, "role": "trader"}
        except Exception as e:
            logger.warning(f"WebSocket auth failed: {e}")
            user = {"username": "anonymous", "user_id": None, "role": "guest"}
        
        await connection_manager.connect(websocket, connection_id, user)
        
        # Send welcome message
        await websocket.send_json({
            "type": "account_connection_established",
            "connection_id": connection_id,
            "timestamp": datetime.now().isoformat(),
            "message": "WebSocket connection established for account updates"
        })
        
        while True:
            # Listen for client messages
            data = await websocket.receive_json()
            await handle_account_websocket_message(connection_id, data)
            
    except WebSocketDisconnect:
        logger.info(f"Account WebSocket {connection_id} disconnected")
    except Exception as e:
        logger.error(f"Account WebSocket error for {connection_id}: {e}")
        await websocket.send_json({
            "type": "error",
            "message": str(e),
            "timestamp": datetime.now().isoformat()
        })
    finally:
        connection_manager.disconnect(connection_id)


@router.websocket("/system-events/{connection_id}")
async def system_events_websocket(websocket: WebSocket, connection_id: str):
    """
    WebSocket endpoint for system events and notifications.
    
    Handles system status, errors, and general notifications.
    """
    user = None
    try:
        # Get user from token (if provided)
        try:
            user = {"username": "websocket_user", "user_id": 1, "role": "trader"}
        except Exception as e:
            logger.warning(f"WebSocket auth failed: {e}")
            user = {"username": "anonymous", "user_id": None, "role": "guest"}
        
        await connection_manager.connect(websocket, connection_id, user)
        
        # Send welcome message
        await websocket.send_json({
            "type": "system_connection_established",
            "connection_id": connection_id,
            "timestamp": datetime.now().isoformat(),
            "message": "WebSocket connection established for system events"
        })
        
        # Send periodic system status updates
        while True:
            await asyncio.sleep(30)  # Send status every 30 seconds
            
            # Get system status
            system_status = {
                "type": "system_status",
                "data": {
                    "active_connections": connection_manager.get_connection_count(),
                    "live_data_service": live_data_service.is_running,
                    "ibkr_connected": await get_ibkr_status(),
                    "timestamp": datetime.now().isoformat()
                }
            }
            
            await connection_manager.send_personal_message(system_status, connection_id)
            
    except WebSocketDisconnect:
        logger.info(f"System events WebSocket {connection_id} disconnected")
    except Exception as e:
        logger.error(f"System events WebSocket error for {connection_id}: {e}")
    finally:
        connection_manager.disconnect(connection_id)


async def handle_websocket_message(connection_id: str, data: dict):
    """Handle incoming WebSocket messages for live data."""
    message_type = data.get("type")
    
    if message_type == "subscribe":
        symbols = data.get("symbols", [])
        for symbol in symbols:
            try:
                # Subscribe to symbol in live data service
                subscription_id = await live_data_service.subscribe_to_symbol(
                    symbol=symbol,
                    callback=lambda sym, quote_data: asyncio.create_task(
                        broadcast_market_data(sym, quote_data)
                    )
                )
                
                # Add to connection's subscriptions
                connection_manager.symbol_subscriptions[connection_id].add(symbol)
                
                # Send confirmation
                await connection_manager.send_personal_message({
                    "type": "subscription_confirmed",
                    "symbol": symbol,
                    "subscription_id": subscription_id,
                    "timestamp": datetime.now().isoformat()
                }, connection_id)
                
            except Exception as e:
                await connection_manager.send_personal_message({
                    "type": "subscription_error",
                    "symbol": symbol,
                    "error": str(e),
                    "timestamp": datetime.now().isoformat()
                }, connection_id)
    
    elif message_type == "unsubscribe":
        symbols = data.get("symbols", [])
        for symbol in symbols:
            # Remove from connection's subscriptions
            if connection_id in connection_manager.symbol_subscriptions:
                connection_manager.symbol_subscriptions[connection_id].discard(symbol)
            
            # Send confirmation
            await connection_manager.send_personal_message({
                "type": "unsubscription_confirmed",
                "symbol": symbol,
                "timestamp": datetime.now().isoformat()
            }, connection_id)
    
    elif message_type == "ping":
        await connection_manager.send_personal_message({
            "type": "pong",
            "timestamp": datetime.now().isoformat()
        }, connection_id)


async def handle_account_websocket_message(connection_id: str, data: dict):
    """Handle incoming WebSocket messages for account updates."""
    message_type = data.get("type")
    
    if message_type == "subscribe_account":
        account_id = data.get("account_id", "default")
        
        # Add to account subscriptions
        connection_manager.account_subscriptions[connection_id] = account_id
        
        # Send initial account data
        try:
            account_summary = await account_service.get_account_summary(account_id=account_id)
            positions = await account_service.get_positions(account_id=account_id)
            
            await connection_manager.send_personal_message({
                "type": "account_data",
                "data": {
                    "account_summary": account_summary.dict() if account_summary else None,
                    "positions": [pos.dict() for pos in positions],
                    "timestamp": datetime.now().isoformat()
                }
            }, connection_id)
            
        except Exception as e:
            await connection_manager.send_personal_message({
                "type": "account_error",
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }, connection_id)
    
    elif message_type == "refresh_account":
        account_id = connection_manager.account_subscriptions.get(connection_id, "default")
        
        try:
            await account_service.refresh_account_data(account_id=account_id)
            
            await connection_manager.send_personal_message({
                "type": "account_refreshed",
                "message": "Account data refreshed successfully",
                "timestamp": datetime.now().isoformat()
            }, connection_id)
            
        except Exception as e:
            await connection_manager.send_personal_message({
                "type": "account_error",
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }, connection_id)


async def broadcast_market_data(symbol: str, quote_data: dict):
    """Broadcast market data to all subscribed connections."""
    message = {
        "type": "market_data",
        "symbol": symbol,
        "data": quote_data,
        "timestamp": datetime.now().isoformat()
    }
    
    await connection_manager.broadcast_to_symbol_subscribers(symbol, message)


async def get_ibkr_status() -> bool:
    """Get IBKR connection status."""
    try:
        from services.core.ibkr_client import ibkr_client
        return await ibkr_client.health_check()
    except Exception:
        return False


# WebSocket stats endpoint
@router.websocket("/stats/{connection_id}")
async def websocket_stats(websocket: WebSocket, connection_id: str):
    """WebSocket endpoint for real-time statistics."""
    try:
        await websocket.accept()
        
        while True:
            stats = {
                "type": "websocket_stats",
                "data": {
                    "active_connections": connection_manager.get_connection_count(),
                    "total_symbol_subscriptions": sum(
                        len(symbols) for symbols in connection_manager.symbol_subscriptions.values()
                    ),
                    "active_account_subscriptions": len(connection_manager.account_subscriptions),
                    "live_data_service_running": live_data_service.is_running,
                    "timestamp": datetime.now().isoformat()
                }
            }
            
            await websocket.send_json(stats)
            await asyncio.sleep(5)  # Send stats every 5 seconds
            
    except WebSocketDisconnect:
        logger.info(f"Stats WebSocket {connection_id} disconnected")
    except Exception as e:
        logger.error(f"Stats WebSocket error: {e}")
