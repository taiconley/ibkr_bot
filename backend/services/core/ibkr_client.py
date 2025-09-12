"""
Interactive Brokers client for the IBKR Trading Platform.

This module provides a high-level interface for connecting to and
communicating with Interactive Brokers TWS/Gateway for market data
and trading operations.
"""

import asyncio
import threading
import time
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Callable, Tuple
from decimal import Decimal
import logging
from dataclasses import dataclass, field
from enum import Enum
from concurrent.futures import Future

try:
    from ibapi.client import EClient
    from ibapi.wrapper import EWrapper
    from ibapi.contract import Contract
    from ibapi.order import Order
    IBAPI_AVAILABLE = True
except ImportError:
    IBAPI_AVAILABLE = False
    EClient = None
    EWrapper = None
    Contract = None
    Order = None

from api.v1.models.data_models import HistoricalBar

logger = logging.getLogger(__name__)

# Import error handler (avoid circular import)
def get_error_handler():
    from .ibkr_error_handler import ibkr_error_handler
    return ibkr_error_handler

# Import configuration manager
def get_config_manager():
    from .ibkr_config import ibkr_config_manager
    return ibkr_config_manager


@dataclass
class PendingRequest:
    """Represents a pending IBKR request."""
    request_id: int
    request_type: str
    future: Future
    timestamp: datetime = field(default_factory=datetime.now)
    timeout: int = 30


class AsyncIBKRWrapper(EWrapper):
    """
    Async IBKR API Wrapper to handle callbacks.
    
    This class handles all the callbacks from the IBKR API and provides
    async/await interface for requests.
    """
    
    def __init__(self, client_ref=None):
        EWrapper.__init__(self)
        self.client_ref = client_ref
        self.pending_requests: Dict[int, PendingRequest] = {}
        self.next_valid_order_id: Optional[int] = None
        self.connection_ready = False
        self.market_data_subscriptions: Dict[int, Dict[str, Any]] = {}
        self.account_data: Dict[str, Any] = {}
        self.positions: Dict[str, Dict[str, Any]] = {}
        self._request_id_counter = 1000
        
    def get_next_request_id(self) -> int:
        """Get next available request ID."""
        self._request_id_counter += 1
        return self._request_id_counter
        
    def error(self, reqId: int, errorCode: int, errorString: str, advancedOrderRejectJson: str = ""):
        """Handle error messages."""
        # Classify error using error handler
        error_handler = get_error_handler()
        error_info = error_handler.classify_error(errorCode, errorString, reqId)
        
        # Handle connection errors
        if errorCode in [502, 504, 1100, 1101, 1102]:
            self.connection_ready = False
            
        # Handle informational messages (don't fail requests)
        if error_info.severity.value == "info":
            logger.info(f"IBKR Info {errorCode}: {errorString} (Request ID: {reqId})")
            return
            
        # Complete pending request with error
        if reqId in self.pending_requests:
            request = self.pending_requests[reqId]
            if not request.future.done():
                # Create exception with error classification info
                exception = Exception(f"IBKR Error {errorCode}: {errorString}")
                exception.error_code = errorCode
                exception.error_info = error_info
                request.future.set_exception(exception)
            del self.pending_requests[reqId]
    
    def historicalData(self, reqId: int, bar):
        """Handle historical data."""
        if reqId not in self.pending_requests:
            return
            
        request = self.pending_requests[reqId]
        if request.request_type != "historical_data":
            return
            
        # Initialize data list if needed
        if not hasattr(request, 'data'):
            request.data = []
        
        # Convert IBKR bar to our HistoricalBar format
        try:
            # Handle different date formats and make timezone-aware (UTC)
            from datetime import timezone
            if len(bar.date) == 8:  # YYYYMMDD format
                timestamp = datetime.strptime(bar.date, "%Y%m%d").replace(tzinfo=timezone.utc)
            else:  # YYYYMMDD HH:MM:SS format
                timestamp = datetime.strptime(bar.date, "%Y%m%d %H:%M:%S").replace(tzinfo=timezone.utc)
                
            historical_bar = HistoricalBar(
                timestamp=timestamp,
                open_price=str(bar.open),
                high_price=str(bar.high),
                low_price=str(bar.low),
                close_price=str(bar.close),
                volume=int(bar.volume),
                wap=str(bar.wap) if hasattr(bar, 'wap') and bar.wap != -1 else None,
                trade_count=int(bar.count) if hasattr(bar, 'count') and bar.count != -1 else None
            )
            
            request.data.append(historical_bar)
            
        except Exception as e:
            logger.error(f"Error processing historical bar: {e}")
    
    def historicalDataEnd(self, reqId: int, start: str, end: str):
        """Handle end of historical data."""
        logger.info(f"Historical data complete for request {reqId}: {start} to {end}")
        
        if reqId in self.pending_requests:
            request = self.pending_requests[reqId]
            if not request.future.done():
                data = getattr(request, 'data', [])
                request.future.set_result(data)
            del self.pending_requests[reqId]
    
    def nextValidId(self, orderId: int):
        """Handle next valid order ID."""
        self.next_valid_order_id = orderId
        self.connection_ready = True
        logger.info(f"Next valid order ID: {orderId} - Connection ready")
    
    def connectAck(self):
        """Handle connection acknowledgment."""
        logger.info("IBKR connection acknowledged")
    
    def connectionClosed(self):
        """Handle connection closed."""
        logger.info("IBKR connection closed")
        self.connection_ready = False
        
        # Cancel all pending requests
        for request in self.pending_requests.values():
            if not request.future.done():
                request.future.set_exception(ConnectionError("Connection closed"))
        self.pending_requests.clear()
    
    def tickPrice(self, reqId: int, tickType: int, price: float, attrib):
        """Handle tick price data."""
        if reqId in self.market_data_subscriptions:
            subscription = self.market_data_subscriptions[reqId]
            symbol = subscription.get('symbol', 'UNKNOWN')
            
            # Map tick types to readable names
            tick_types = {
                1: 'bid',
                2: 'ask',
                4: 'last',
                6: 'high',
                7: 'low',
                9: 'close'
            }
            
            tick_name = tick_types.get(tickType, f'tick_{tickType}')
            
            # Call callback if provided
            callback = subscription.get('callback')
            if callback:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        # Schedule the coroutine in the main event loop
                        try:
                            # Use the stored main loop from the client
                            if hasattr(self.client_ref, 'main_loop') and self.client_ref.main_loop:
                                asyncio.run_coroutine_threadsafe(
                                    callback(symbol, {tick_name: price, 'timestamp': datetime.now()}),
                                    self.client_ref.main_loop
                                )
                            else:
                                # Fallback: try to get current loop
                                loop = asyncio.get_running_loop()
                                asyncio.run_coroutine_threadsafe(
                                    callback(symbol, {tick_name: price, 'timestamp': datetime.now()}),
                                    loop
                                )
                        except RuntimeError:
                            # No event loop running, skip async callback
                            logger.warning(f"No event loop available for async callback for {symbol}")
                    else:
                        callback(symbol, {tick_name: price, 'timestamp': datetime.now()})
                except Exception as e:
                    logger.error(f"Error in market data callback: {e}")
    
    def tickSize(self, reqId: int, tickType: int, size: int):
        """Handle tick size data."""
        if reqId in self.market_data_subscriptions:
            subscription = self.market_data_subscriptions[reqId]
            symbol = subscription.get('symbol', 'UNKNOWN')
            
            # Map tick types to readable names
            tick_types = {
                0: 'bid_size',
                3: 'ask_size',
                5: 'last_size',
                8: 'volume'
            }
            
            tick_name = tick_types.get(tickType, f'size_{tickType}')
            
            # Call callback if provided
            callback = subscription.get('callback')
            if callback:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        # Schedule the coroutine in the main event loop
                        try:
                            # Use the stored main loop from the client
                            if hasattr(self.client_ref, 'main_loop') and self.client_ref.main_loop:
                                asyncio.run_coroutine_threadsafe(
                                    callback(symbol, {tick_name: size, 'timestamp': datetime.now()}),
                                    self.client_ref.main_loop
                                )
                            else:
                                # Fallback: try to get current loop
                                loop = asyncio.get_running_loop()
                                asyncio.run_coroutine_threadsafe(
                                    callback(symbol, {tick_name: size, 'timestamp': datetime.now()}),
                                    loop
                                )
                        except RuntimeError:
                            # No event loop running, skip async callback
                            logger.warning(f"No event loop available for async callback for {symbol}")
                    else:
                        callback(symbol, {tick_name: size, 'timestamp': datetime.now()})
                except Exception as e:
                    logger.error(f"Error in market data callback: {e}")
    
    def accountSummary(self, reqId: int, account: str, tag: str, value: str, currency: str):
        """Handle account summary data."""
        if reqId not in self.pending_requests:
            return
            
        request = self.pending_requests[reqId]
        if request.request_type != "account_summary":
            return
            
        # Initialize account data if needed
        if not hasattr(request, 'account_data'):
            request.account_data = {}
            
        request.account_data[tag] = {
            'value': value,
            'currency': currency,
            'account': account
        }
    
    def accountSummaryEnd(self, reqId: int):
        """Handle end of account summary."""
        if reqId in self.pending_requests:
            request = self.pending_requests[reqId]
            if not request.future.done():
                account_data = getattr(request, 'account_data', {})
                request.future.set_result(account_data)
            del self.pending_requests[reqId]
    
    def position(self, account: str, contract, position: float, avgCost: float):
        """Handle position updates."""
        try:
            symbol = getattr(contract, 'symbol', 'UNKNOWN')
            logger.info(f"Position update: {symbol} - Position: {position}, Avg Cost: {avgCost}")
            
            # Store position data
            position_key = f"{account}_{symbol}"
            self.positions[position_key] = {
                'account': account,
                'symbol': symbol,
                'position': position,
                'avg_cost': avgCost,
                'contract': contract,
                'timestamp': datetime.now()
            }
            
        except Exception as e:
            logger.error(f"Error handling position update: {e}")
    
    def positionEnd(self):
        """Handle end of position updates."""
        logger.info("Position updates complete")
        
        # Complete any pending position requests
        for request in list(self.pending_requests.values()):
            if request.request_type == "positions" and not request.future.done():
                positions_data = list(self.positions.values())
                request.future.set_result(positions_data)
    
    def orderStatus(self, orderId: int, status: str, filled: float, remaining: float,
                   avgFillPrice: float, permId: int, parentId: int, lastFillPrice: float,
                   clientId: int, whyHeld: str, mktCapPrice: float):
        """Handle order status updates."""
        logger.info(f"Order {orderId} status: {status}, Filled: {filled}, Remaining: {remaining}")
        
        # Could emit order status events here
        # TODO: Implement order status event emission
    
    def openOrder(self, orderId: int, contract, order, orderState):
        """Handle open order updates."""
        symbol = getattr(contract, 'symbol', 'UNKNOWN')
        action = getattr(order, 'action', 'UNKNOWN')
        quantity = getattr(order, 'totalQuantity', 0)
        
        logger.info(f"Open order {orderId}: {action} {quantity} {symbol}")
        
        # Could store open orders here
        # TODO: Implement open order tracking
    
    def openOrderEnd(self):
        """Handle end of open orders."""
        logger.info("Open orders update complete")


class ConnectionStatus(str, Enum):
    """IBKR connection status."""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    RECONNECTING = "reconnecting"
    ERROR = "error"


@dataclass
class IBKRConfig:
    """IBKR connection configuration."""
    host: str = "127.0.0.1"
    port: int = 7497  # TWS paper trading port
    client_id: int = 1
    timeout: int = 30
    auto_reconnect: bool = True
    max_reconnect_attempts: int = 5
    reconnect_delay: int = 5
    market_data_type: int = 4  # 1=live, 2=frozen, 3=delayed, 4=delayed-frozen


class ContractResolver:
    """Resolves symbols to IBKR contracts."""
    
    @staticmethod
    def create_stock_contract(symbol: str, exchange: str = "SMART", currency: str = "USD") -> Optional[Any]:
        """Create a stock contract."""
        if not IBAPI_AVAILABLE or not Contract:
            return None
            
        contract = Contract()
        contract.symbol = symbol
        contract.secType = "STK"
        contract.exchange = exchange
        contract.currency = currency
        return contract
    
    @staticmethod
    def create_forex_contract(symbol: str) -> Optional[Any]:
        """Create a forex contract."""
        if not IBAPI_AVAILABLE or not Contract:
            return None
            
        # Symbol should be like "EURUSD"
        if len(symbol) != 6:
            raise ValueError("Forex symbol must be 6 characters (e.g., EURUSD)")
            
        contract = Contract()
        contract.symbol = symbol[:3]
        contract.secType = "CASH"
        contract.currency = symbol[3:]
        contract.exchange = "IDEALPRO"
        return contract
    
    @staticmethod
    def create_futures_contract(symbol: str, exchange: str, expiry: str) -> Optional[Any]:
        """Create a futures contract."""
        if not IBAPI_AVAILABLE or not Contract:
            return None
            
        contract = Contract()
        contract.symbol = symbol
        contract.secType = "FUT"
        contract.exchange = exchange
        contract.lastTradeDateOrContractMonth = expiry
        return contract


class AsyncIBKRClient:
    """
    Async Interactive Brokers client with full TWS/Gateway integration.
    
    This client provides async/await interface for all IBKR operations
    including historical data, real-time data, account info, and trading.
    """
    
    def __init__(self, config: Optional[Any] = None):
        # Use configuration manager if no config provided
        if config is None:
            from .ibkr_config import ibkr_config_manager
            self.config = ibkr_config_manager.load_config()
        else:
            self.config = config
            
        self.status = ConnectionStatus.DISCONNECTED
        self.connection_callbacks: List[Callable] = []
        self.reconnect_attempts = 0
        self.last_error: Optional[str] = None
        
        # IBKR components
        self.wrapper: Optional[AsyncIBKRWrapper] = None
        self.client: Optional[EClient] = None
        self.api_thread: Optional[threading.Thread] = None
        self.main_loop: Optional[asyncio.AbstractEventLoop] = None
        
        # Mock mode for development
        self.mock_mode = not IBAPI_AVAILABLE
        self.mock_data_cache: Dict[str, List[HistoricalBar]] = {}
        
        if not IBAPI_AVAILABLE:
            logger.warning("IBAPI not available - running in mock mode")
    
    async def connect(self) -> bool:
        """
        Connect to IBKR TWS/Gateway.
        
        Returns:
            True if connection successful, False otherwise
        """
        try:
            # Force cleanup of any existing connection
            if self.status == ConnectionStatus.CONNECTED or self.client is not None:
                logger.warning("Found existing connection during connect, cleaning up first")
                await self.disconnect()
                # Extra delay after forced cleanup and increment client ID to avoid conflicts
                # IBKR needs significant time to release the previous client ID
                await asyncio.sleep(6.0)  # Increased from 3.0 to 6.0 seconds
                # Use a different client ID to avoid IBKR conflicts (IBKR supports 1-32)
                # Increment client ID, wrapping around if necessary
                old_client_id = self.config.client_id
                self.config.client_id = (self.config.client_id % 32) + 1
                logger.info(f"Changed client ID from {old_client_id} to {self.config.client_id} to avoid conflicts")
            
            logger.info(f"Connecting to IBKR at {self.config.host}:{self.config.port} with client ID {self.config.client_id}")
            self.status = ConnectionStatus.CONNECTING
            
            if self.mock_mode:
                # Simulate connection delay
                await asyncio.sleep(1)
                self.status = ConnectionStatus.CONNECTED
                logger.info("Connected to IBKR (mock mode)")
                await self._notify_connection_callbacks(True)
                return True
            
            # Create wrapper and client
            self.wrapper = AsyncIBKRWrapper(client_ref=self)
            self.client = EClient(self.wrapper)
            
            # Connect to TWS/Gateway with timeout protection
            try:
                # Store the main event loop for callbacks
                self.main_loop = asyncio.get_running_loop()
                # Run connection in thread pool to avoid blocking
                loop = self.main_loop
                await asyncio.wait_for(
                    loop.run_in_executor(
                        None, 
                        self.client.connect, 
                        self.config.host, 
                        self.config.port, 
                        self.config.client_id
                    ),
                    timeout=5.0  # 5 second timeout for initial connection
                )
                
                # Start API thread
                self.api_thread = threading.Thread(target=self.client.run, daemon=True)
                self.api_thread.start()
                
                # Wait for connection to be ready
                max_wait_time = min(self.config.connection_timeout, 15)  # Cap at 15 seconds max
                wait_time = 0
                
                while wait_time < max_wait_time:
                    if self.client.isConnected() and self.wrapper.connection_ready:
                        break
                    await asyncio.sleep(0.1)
                    wait_time += 0.1
                    
            except asyncio.TimeoutError:
                logger.warning("IBKR connection attempt timed out")
                self.status = ConnectionStatus.ERROR
                self.last_error = "Connection timeout"
                return False
            
            if self.client.isConnected() and self.wrapper.connection_ready:
                self.status = ConnectionStatus.CONNECTED
                self.reconnect_attempts = 0
                
                # Set market data type
                self.client.reqMarketDataType(self.config.market_data_type)
                
                await self._notify_connection_callbacks(True)
                logger.info("Successfully connected to IBKR")
                return True
            else:
                raise ConnectionError("Failed to establish connection to IBKR within timeout")
                
        except Exception as e:
            self.status = ConnectionStatus.ERROR
            self.last_error = str(e)
            logger.error(f"Failed to connect to IBKR: {e}")
            await self._notify_connection_callbacks(False)
            return False
    
    async def disconnect(self):
        """Disconnect from IBKR."""
        try:
            logger.info("Disconnecting from IBKR")
            
            if self.mock_mode:
                self.status = ConnectionStatus.DISCONNECTED
                self.last_error = None
                logger.info("Disconnected from IBKR (mock mode)")
                return
            
            # Always attempt cleanup regardless of current status
            if self.client:
                try:
                    # Cancel all market data subscriptions
                    if hasattr(self.wrapper, 'market_data_subscriptions'):
                        for req_id in list(self.wrapper.market_data_subscriptions.keys()):
                            try:
                                self.client.cancelMktData(req_id)
                            except Exception as e:
                                logger.debug(f"Error canceling market data {req_id}: {e}")
                    
                    # Disconnect the client using proper IBKR method
                    self.client.disconnect()
                    logger.debug("IBKR client disconnect() called")
                except Exception as e:
                    logger.warning(f"Error during client disconnect: {e}")
            
            # Force thread termination with more aggressive cleanup
            if self.api_thread and self.api_thread.is_alive():
                logger.debug("Waiting for API thread to finish...")
                self.api_thread.join(timeout=8)  # Increased timeout
                if self.api_thread.is_alive():
                    logger.warning("API thread did not terminate gracefully, forcing cleanup")
                    # Give it more time for IBKR to release resources
                    await asyncio.sleep(3)
            
            # Clear any pending requests before cleanup
            if hasattr(self, 'wrapper') and self.wrapper and hasattr(self.wrapper, 'pending_requests'):
                logger.debug("Clearing pending requests")
                self.wrapper.pending_requests.clear()
            
            # Complete cleanup
            self.status = ConnectionStatus.DISCONNECTED
            self.last_error = None
            self.wrapper = None
            self.client = None
            self.api_thread = None
            self.main_loop = None
            self.reconnect_attempts = 0
            
            # Notify callbacks
            await self._notify_connection_callbacks(False)
            
            # Longer delay to ensure IBKR fully releases the connection and client ID
            # IBKR needs significant time to properly release resources
            await asyncio.sleep(5.0)  # Increased from 2.0 to 5.0 seconds
            
            logger.info("Successfully disconnected from IBKR")
                
        except Exception as e:
            logger.error(f"Error during IBKR disconnect: {e}")
            # Force cleanup even on error
            self.status = ConnectionStatus.DISCONNECTED
            self.wrapper = None
            self.client = None
            self.api_thread = None
            self.main_loop = None
    
    async def get_historical_data(
        self,
        symbol: str,
        start_date: datetime,
        end_date: datetime,
        bar_size: str = "1 day",
        data_type: str = "TRADES"
    ) -> List[HistoricalBar]:
        """
        Fetch historical data from IBKR.
        
        Args:
            symbol: Stock symbol
            start_date: Start date
            end_date: End date
            bar_size: Bar size (e.g., "1 day", "1 hour", "5 mins")
            data_type: Data type ("TRADES", "MIDPOINT", "BID", "ASK")
            
        Returns:
            List of historical bars
        """
        try:
            if self.status != ConnectionStatus.CONNECTED:
                if not await self.connect():
                    raise ConnectionError("Failed to connect to IBKR")
            
            logger.info(f"Fetching historical data for {symbol}: {start_date} to {end_date}")
            
            if self.mock_mode:
                return await self._get_mock_historical_data(symbol, start_date, end_date, bar_size)
            
            # Create contract
            contract = ContractResolver.create_stock_contract(symbol)
            if not contract:
                raise ValueError(f"Could not create contract for symbol: {symbol}")
            
            # Create request
            req_id = self.wrapper.get_next_request_id()
            future = Future()
            
            request = PendingRequest(
                request_id=req_id,
                request_type="historical_data",
                future=future,
                timeout=60  # Historical data can take longer
            )
            
            self.wrapper.pending_requests[req_id] = request
            
            # Calculate duration
            duration_delta = end_date - start_date
            duration_days = duration_delta.days
            
            # Handle edge cases for very short durations
            if duration_days == 0:
                # For same-day requests, extend to at least 1 day to get valid data
                # IBKR doesn't handle very short durations well
                logger.warning(f"Duration too short for {symbol} ({duration_delta}), extending to 1 day")
                duration_str = "1 D"
                # Also adjust the start_date to ensure we get the requested data
                start_date = end_date - timedelta(days=1)
            elif duration_days < 1:
                # For durations less than a day, use 1 day minimum
                logger.info(f"Extending short duration for {symbol} to 1 day")
                duration_str = "1 D"
            elif duration_days < 7:
                # For short durations, use days but ensure minimum of 1
                duration_str = f"{max(1, duration_days)} D"
            elif duration_days < 30:
                # Use days for durations less than a month
                duration_str = f"{duration_days} D"
            elif duration_days < 365:
                # Use weeks for durations less than a year
                weeks = duration_days // 7
                duration_str = f"{max(1, weeks)} W"
            else:
                # Use months for very long durations
                months = duration_days // 30
                duration_str = f"{max(1, months)} M"
                
            logger.debug(f"Calculated duration for {symbol}: {duration_str} (original: {duration_delta})")
            
            # Request historical data
            self.client.reqHistoricalData(
                req_id,
                contract,
                end_date.strftime("%Y%m%d %H:%M:%S UTC"),
                duration_str,
                bar_size,
                data_type,
                1,  # useRTH (regular trading hours)
                1,  # formatDate
                False,  # keepUpToDate
                []  # chartOptions
            )
            
            # Wait for response with retry logic
            try:
                result = await asyncio.wait_for(
                    asyncio.wrap_future(future),
                    timeout=request.timeout
                )
                logger.info(f"Retrieved {len(result)} historical bars for {symbol}")
                return result
                
            except asyncio.TimeoutError:
                # Clean up pending request
                if req_id in self.wrapper.pending_requests:
                    del self.wrapper.pending_requests[req_id]
                raise TimeoutError(f"Historical data request timed out for {symbol}")
                
            except Exception as e:
                # Clean up pending request
                if req_id in self.wrapper.pending_requests:
                    del self.wrapper.pending_requests[req_id]
                
                # Check if error has retry information
                if hasattr(e, 'error_info') and e.error_info.is_retryable:
                    error_handler = get_error_handler()
                    logger.info(f"Attempting retry for historical data request: {symbol}")
                    
                    # Use error handler retry logic
                    return await error_handler.handle_error_with_retry(
                        self.get_historical_data,
                        f"historical_data_{symbol}",
                        e.error_code,
                        str(e),
                        req_id,
                        symbol, start_date, end_date, bar_size, data_type
                    )
                else:
                    raise
            
        except Exception as e:
            logger.error(f"Error fetching historical data for {symbol}: {e}")
            raise
    
    async def subscribe_market_data(
        self,
        symbol: str,
        callback: Callable[[str, Dict[str, Any]], None]
    ) -> int:
        """
        Subscribe to real-time market data.
        
        Args:
            symbol: Stock symbol
            callback: Callback function for data updates
            
        Returns:
            Subscription ID
        """
        try:
            if self.status != ConnectionStatus.CONNECTED:
                if not await self.connect():
                    raise ConnectionError("Failed to connect to IBKR")
            
            logger.info(f"Subscribing to market data for {symbol}")
            
            if self.mock_mode:
                # Return mock subscription ID
                subscription_id = hash(symbol) % 10000
                logger.info(f"Mock subscription created for {symbol} (ID: {subscription_id})")
                return subscription_id
            
            # Create contract
            contract = ContractResolver.create_stock_contract(symbol)
            if not contract:
                raise ValueError(f"Could not create contract for symbol: {symbol}")
            
            # Create subscription
            req_id = self.wrapper.get_next_request_id()
            
            self.wrapper.market_data_subscriptions[req_id] = {
                'symbol': symbol,
                'callback': callback,
                'contract': contract
            }
            
            # Request market data
            self.client.reqMktData(req_id, contract, "", False, False, [])
            
            logger.info(f"Market data subscription created for {symbol} (ID: {req_id})")
            return req_id
            
        except Exception as e:
            logger.error(f"Error subscribing to market data for {symbol}: {e}")
            raise
    
    async def unsubscribe_market_data(self, subscription_id: int):
        """
        Unsubscribe from real-time market data.
        
        Args:
            subscription_id: Subscription ID to cancel
        """
        try:
            logger.info(f"Unsubscribing from market data (ID: {subscription_id})")
            
            if self.mock_mode:
                logger.info(f"Mock subscription {subscription_id} cancelled")
                return
            
            # Cancel market data
            self.client.cancelMktData(subscription_id)
            
            # Remove subscription
            if subscription_id in self.wrapper.market_data_subscriptions:
                del self.wrapper.market_data_subscriptions[subscription_id]
                
            logger.info(f"Market data subscription {subscription_id} cancelled")
            
        except Exception as e:
            logger.error(f"Error unsubscribing from market data: {e}")
    
    async def get_account_info(self) -> Dict[str, Any]:
        """
        Get account information.
        
        Returns:
            Dictionary with account information
        """
        try:
            if self.status != ConnectionStatus.CONNECTED:
                if not await self.connect():
                    raise ConnectionError("Failed to connect to IBKR")
            
            if self.mock_mode:
                return {
                    "account_id": "DU123456",
                    "net_liquidation": 100000.0,
                    "available_funds": 95000.0,
                    "buying_power": 190000.0,
                    "currency": "USD",
                    "day_trades_remaining": 3,
                    "maintenance_margin": 5000.0
                }
            
            # Create request
            req_id = self.wrapper.get_next_request_id()
            future = Future()
            
            request = PendingRequest(
                request_id=req_id,
                request_type="account_summary",
                future=future
            )
            
            self.wrapper.pending_requests[req_id] = request
            
            # Request account summary
            tags = "NetLiquidation,AvailableFunds,BuyingPower,DayTradesRemaining,MaintMarginReq"
            self.client.reqAccountSummary(req_id, "All", tags)
            
            # Wait for response
            try:
                result = await asyncio.wait_for(
                    asyncio.wrap_future(future),
                    timeout=request.timeout
                )
                
                # Process account data
                processed_data = {}
                for tag, data in result.items():
                    if tag == "NetLiquidation":
                        processed_data["net_liquidation"] = float(data["value"])
                    elif tag == "AvailableFunds":
                        processed_data["available_funds"] = float(data["value"])
                    elif tag == "BuyingPower":
                        processed_data["buying_power"] = float(data["value"])
                    elif tag == "DayTradesRemaining":
                        processed_data["day_trades_remaining"] = int(data["value"])
                    elif tag == "MaintMarginReq":
                        processed_data["maintenance_margin"] = float(data["value"])
                
                processed_data["account_id"] = list(result.values())[0]["account"] if result else "Unknown"
                processed_data["currency"] = list(result.values())[0]["currency"] if result else "USD"
                
                return processed_data
                
            except asyncio.TimeoutError:
                if req_id in self.wrapper.pending_requests:
                    del self.wrapper.pending_requests[req_id]
                raise TimeoutError("Account info request timed out")
            
        except Exception as e:
            logger.error(f"Error getting account info: {e}")
            raise
    
    async def place_order(
        self,
        symbol: str,
        action: str,  # "BUY" or "SELL"
        quantity: int,
        order_type: str = "MKT",
        limit_price: Optional[float] = None
    ) -> int:
        """
        Place a trading order.
        
        Args:
            symbol: Stock symbol
            action: "BUY" or "SELL"
            quantity: Number of shares
            order_type: Order type ("MKT", "LMT", "STP", etc.)
            limit_price: Limit price (for limit orders)
            
        Returns:
            Order ID
        """
        try:
            if self.status != ConnectionStatus.CONNECTED:
                if not await self.connect():
                    raise ConnectionError("Failed to connect to IBKR")
            
            logger.info(f"Placing {action} order for {quantity} shares of {symbol}")
            
            if self.mock_mode:
                # Return mock order ID
                order_id = hash(f"{symbol}{action}{quantity}") % 100000
                logger.info(f"Mock order placed: {order_id}")
                return order_id
            
            # Create contract
            contract = ContractResolver.create_stock_contract(symbol)
            if not contract:
                raise ValueError(f"Could not create contract for symbol: {symbol}")
            
            # Create order
            order = Order()
            order.action = action
            order.totalQuantity = quantity
            order.orderType = order_type
            
            if order_type == "LMT" and limit_price:
                order.lmtPrice = limit_price
            
            # Get order ID
            order_id = self.wrapper.next_valid_order_id
            if order_id is None:
                raise RuntimeError("No valid order ID available")
            
            # Place order
            self.client.placeOrder(order_id, contract, order)
            
            logger.info(f"Order placed: {order_id}")
            return order_id
            
        except Exception as e:
            logger.error(f"Error placing order: {e}")
            raise
    
    async def get_positions(self, account: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get account positions.
        
        Args:
            account: Account identifier (optional)
            
        Returns:
            List of position dictionaries
        """
        try:
            if self.status != ConnectionStatus.CONNECTED:
                if not await self.connect():
                    raise ConnectionError("Failed to connect to IBKR")
            
            if self.mock_mode:
                # Return mock positions
                return [
                    {
                        'account': account or 'DU123456',
                        'symbol': 'AAPL',
                        'position': 100,
                        'avg_cost': 220.50,
                        'timestamp': datetime.now()
                    },
                    {
                        'account': account or 'DU123456',
                        'symbol': 'GOOGL',
                        'position': 50,
                        'avg_cost': 165.25,
                        'timestamp': datetime.now()
                    }
                ]
            
            # Create request
            req_id = self.wrapper.get_next_request_id()
            future = Future()
            
            request = PendingRequest(
                request_id=req_id,
                request_type="positions",
                future=future
            )
            
            self.wrapper.pending_requests[req_id] = request
            
            # Request positions
            self.client.reqPositions()
            
            # Wait for response
            try:
                result = await asyncio.wait_for(
                    asyncio.wrap_future(future),
                    timeout=request.timeout
                )
                
                # Filter by account if specified
                if account:
                    result = [pos for pos in result if pos.get('account') == account]
                
                logger.info(f"Retrieved {len(result)} positions")
                return result
                
            except asyncio.TimeoutError:
                if req_id in self.wrapper.pending_requests:
                    del self.wrapper.pending_requests[req_id]
                raise TimeoutError("Position request timed out")
            
        except Exception as e:
            logger.error(f"Error getting positions: {e}")
            raise
    
    def add_connection_callback(self, callback: Callable[[bool], None]):
        """Add callback for connection status changes."""
        self.connection_callbacks.append(callback)
    
    def remove_connection_callback(self, callback: Callable[[bool], None]):
        """Remove connection callback."""
        if callback in self.connection_callbacks:
            self.connection_callbacks.remove(callback)
    
    async def health_check(self) -> bool:
        """
        Check IBKR connection health.
        
        Returns:
            True if connection is healthy, False otherwise
        """
        try:
            if self.status != ConnectionStatus.CONNECTED:
                return False
            
            if self.mock_mode:
                return True
            
            # Check if client is still connected
            return self.client.isConnected() if self.client else False
            
        except Exception as e:
            logger.error(f"IBKR health check failed: {e}")
            return False
    
    # Private methods
    
    async def _notify_connection_callbacks(self, connected: bool):
        """Notify all connection callbacks."""
        for callback in self.connection_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(connected)
                else:
                    callback(connected)
            except Exception as e:
                logger.error(f"Error in connection callback: {e}")
    
    async def _get_mock_historical_data(
        self,
        symbol: str,
        start_date: datetime,
        end_date: datetime,
        bar_size: str
    ) -> List[HistoricalBar]:
        """Generate mock historical data for development."""
        cache_key = f"{symbol}_{start_date.date()}_{end_date.date()}_{bar_size}"
        
        if cache_key in self.mock_data_cache:
            return self.mock_data_cache[cache_key]
        
        # Generate mock data with realistic current prices
        bars = []
        current_date = start_date
        
        # Use realistic base prices for common symbols
        realistic_prices = {
            "AAPL": 230.0,
            "GOOGL": 170.0,
            "MSFT": 420.0,
            "AMZN": 180.0,
            "TSLA": 250.0,
            "META": 500.0,
            "NVDA": 130.0,
            "AMD": 140.0,
            "NFLX": 450.0,
            "BABA": 90.0,
        }
        
        base_price = realistic_prices.get(symbol.upper(), 150.0)
        
        while current_date <= end_date:
            # Simple random walk for mock prices with realistic volatility
            import random
            volatility_percent = random.uniform(-0.02, 0.02)  # -2% to +2%
            price_change = base_price * volatility_percent
            base_price = max(1.0, base_price + price_change)
            
            # Create OHLC data with realistic intraday volatility
            open_price = base_price
            daily_range_percent = random.uniform(0.005, 0.015)  # 0.5% to 1.5%
            daily_range = open_price * daily_range_percent
            
            high_price = open_price + random.uniform(0, daily_range)
            low_price = open_price - random.uniform(0, daily_range)
            close_price = low_price + random.uniform(0, high_price - low_price)
            
            volume = random.randint(10000000, 100000000)  # 10M to 100M shares
            
            bar = HistoricalBar(
                timestamp=current_date,
                open_price=f"{open_price:.2f}",
                high_price=f"{high_price:.2f}",
                low_price=f"{low_price:.2f}",
                close_price=f"{close_price:.2f}",
                volume=volume,
                wap=f"{(high_price + low_price + close_price) / 3:.2f}",
                trade_count=random.randint(100, 1000)
            )
            
            bars.append(bar)
            base_price = close_price
            
            # Increment date based on bar size
            if "day" in bar_size:
                current_date += timedelta(days=1)
            elif "hour" in bar_size:
                current_date += timedelta(hours=1)
            elif "min" in bar_size:
                minutes = int(bar_size.split()[0])
                current_date += timedelta(minutes=minutes)
            else:
                current_date += timedelta(days=1)  # Default
        
        # Cache the generated data
        self.mock_data_cache[cache_key] = bars
        
        logger.info(f"Generated {len(bars)} mock bars for {symbol}")
        return bars


# Global IBKR client instance
ibkr_client = AsyncIBKRClient()


# Backwards compatibility - keep old IBKRClient class
class IBKRClient(AsyncIBKRClient):
    """Backwards compatible IBKRClient class."""
    pass