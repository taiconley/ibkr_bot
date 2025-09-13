"""
Account Service for the IBKR Trading Platform.

This service handles account information, positions, cash balances,
and portfolio management operations with IBKR integration.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from decimal import Decimal
import logging
from dataclasses import dataclass, field
from enum import Enum

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, desc
from sqlalchemy.orm import selectinload

from app.database import get_db
from services.core.ibkr_client import ibkr_client
from services.core.cache_manager import cache_manager
from services.core.event_system import event_dispatcher, AccountUpdateEvent
from api.v1.models.trading_models import AccountSummary, Position, Order, CashBalance

logger = logging.getLogger(__name__)


class PositionStatus(str, Enum):
    """Position status types."""
    OPEN = "open"
    CLOSED = "closed"
    CLOSING = "closing"


@dataclass
class AccountInfo:
    """Account information data structure."""
    account_id: str
    account_type: str = "PAPER"  # PAPER or LIVE
    net_liquidation: Optional[Decimal] = None
    available_funds: Optional[Decimal] = None
    buying_power: Optional[Decimal] = None
    maintenance_margin: Optional[Decimal] = None
    day_trades_remaining: Optional[int] = None
    currency: str = "USD"
    last_updated: datetime = field(default_factory=datetime.now)


@dataclass
class PositionInfo:
    """Position information data structure."""
    symbol: str
    position: int  # Positive for long, negative for short
    avg_cost: Decimal
    market_price: Optional[Decimal] = None
    market_value: Optional[Decimal] = None
    unrealized_pnl: Optional[Decimal] = None
    realized_pnl: Optional[Decimal] = None
    currency: str = "USD"
    last_updated: datetime = field(default_factory=datetime.now)


class AccountService:
    """
    Service for managing account information and positions.
    
    Provides methods for retrieving account summaries, positions,
    cash balances, and portfolio information from IBKR.
    """
    
    def __init__(self):
        self.cache_ttl = 30  # 30 seconds cache for account data
        self.position_cache_ttl = 60  # 1 minute cache for positions
        self.account_cache: Dict[str, AccountInfo] = {}
        self.position_cache: Dict[str, List[PositionInfo]] = {}
        self.last_account_update: Optional[datetime] = None
        self.last_position_update: Optional[datetime] = None
        
        # Statistics
        self.stats = {
            'account_requests': 0,
            'position_requests': 0,
            'cache_hits': 0,
            'cache_misses': 0,
            'errors': 0,
            'last_update': None
        }
    
    async def get_account_summary(
        self,
        account_id: Optional[str] = None,
        use_cache: bool = True,
        force_refresh: bool = False
    ) -> Optional[AccountSummary]:
        """
        Get account summary information.
        
        Args:
            account_id: Specific account ID (optional)
            use_cache: Whether to use cached data
            force_refresh: Force refresh from IBKR
            
        Returns:
            Account summary or None if not available
        """
        try:
            self.stats['account_requests'] += 1
            logger.info(f"Getting account summary for account: {account_id or 'default'}")
            
            # Check cache first
            cache_key = account_id or "default"
            if (use_cache and not force_refresh and 
                cache_key in self.account_cache and
                self.last_account_update and
                (datetime.now() - self.last_account_update).total_seconds() < self.cache_ttl):
                
                self.stats['cache_hits'] += 1
                account_info = self.account_cache[cache_key]
                return self._convert_to_account_summary(account_info)
            
            self.stats['cache_misses'] += 1
            
            # Fetch from IBKR
            account_data = await ibkr_client.get_account_info()
            
            if not account_data:
                logger.warning("No account data received from IBKR")
                return None
            
            # Convert to AccountInfo
            account_info = AccountInfo(
                account_id=account_data.get("account_id", "Unknown"),
                net_liquidation=Decimal(str(account_data.get("net_liquidation", 0))),
                available_funds=Decimal(str(account_data.get("available_funds", 0))),
                buying_power=Decimal(str(account_data.get("buying_power", 0))),
                maintenance_margin=Decimal(str(account_data.get("maintenance_margin", 0))),
                day_trades_remaining=account_data.get("day_trades_remaining", 0),
                currency=account_data.get("currency", "USD")
            )
            
            # Cache the result
            self.account_cache[cache_key] = account_info
            self.last_account_update = datetime.now()
            
            # Cache in Redis for cross-service access
            await cache_manager.set(
                f"account_summary:{cache_key}",
                account_info.__dict__,
                expire=self.cache_ttl
            )
            
            self.stats['last_update'] = datetime.now()
            
            return self._convert_to_account_summary(account_info)
            
        except Exception as e:
            self.stats['errors'] += 1
            logger.error(f"Error getting account summary: {e}")
            return None
    
    async def get_positions(
        self,
        account_id: Optional[str] = None,
        symbol: Optional[str] = None,
        use_cache: bool = True,
        force_refresh: bool = False
    ) -> List[Position]:
        """
        Get account positions.
        
        Args:
            account_id: Specific account ID (optional)
            symbol: Filter by symbol (optional)
            use_cache: Whether to use cached data
            force_refresh: Force refresh from IBKR
            
        Returns:
            List of positions
        """
        try:
            self.stats['position_requests'] += 1
            logger.info(f"Getting positions for account: {account_id or 'default'}")
            
            # Check cache first
            cache_key = account_id or "default"
            if (use_cache and not force_refresh and 
                cache_key in self.position_cache and
                self.last_position_update and
                (datetime.now() - self.last_position_update).total_seconds() < self.position_cache_ttl):
                
                self.stats['cache_hits'] += 1
                positions = self.position_cache[cache_key]
                
                # Filter by symbol if requested
                if symbol:
                    positions = [p for p in positions if p.symbol.upper() == symbol.upper()]
                
                return [self._convert_to_position(pos) for pos in positions]
            
            self.stats['cache_misses'] += 1
            
            # Get positions from IBKR
            try:
                ibkr_positions = await ibkr_client.get_positions(account_id)
                positions = []
                
                for pos_data in ibkr_positions:
                    position_info = PositionInfo(
                        symbol=pos_data.get('symbol', 'UNKNOWN'),
                        position=int(pos_data.get('position', 0)),
                        avg_cost=Decimal(str(pos_data.get('avg_cost', 0))),
                        market_price=None,  # Will be updated with live data
                        market_value=None,  # Will be calculated
                        unrealized_pnl=None,  # Will be calculated
                        realized_pnl=Decimal('0'),
                        currency="USD"
                    )
                    
                    # Calculate market value and P&L if we have market price
                    # TODO: Get current market prices for P&L calculation
                    
                    positions.append(position_info)
                    
            except Exception as e:
                logger.warning(f"Failed to get positions from IBKR, using mock data: {e}")
                positions = await self._get_mock_positions()
            
            # Cache the result
            self.position_cache[cache_key] = positions
            self.last_position_update = datetime.now()
            
            # Cache in Redis
            await cache_manager.set(
                f"positions:{cache_key}",
                [pos.__dict__ for pos in positions],
                expire=self.position_cache_ttl
            )
            
            # Filter by symbol if requested
            if symbol:
                positions = [p for p in positions if p.symbol.upper() == symbol.upper()]
            
            self.stats['last_update'] = datetime.now()
            
            return [self._convert_to_position(pos) for pos in positions]
            
        except Exception as e:
            self.stats['errors'] += 1
            logger.error(f"Error getting positions: {e}")
            return []
    
    async def get_cash_balances(
        self,
        account_id: Optional[str] = None,
        currency: Optional[str] = None
    ) -> List[CashBalance]:
        """
        Get cash balances by currency.
        
        Args:
            account_id: Specific account ID (optional)
            currency: Filter by currency (optional)
            
        Returns:
            List of cash balances
        """
        try:
            logger.info(f"Getting cash balances for account: {account_id or 'default'}")
            
            # Get account summary first
            account_summary = await self.get_account_summary(account_id)
            if not account_summary:
                return []
            
            # For now, return single USD balance
            # TODO: Implement multi-currency support
            balances = [
                CashBalance(
                    currency="USD",
                    cash_balance=account_summary.available_funds or Decimal('0'),
                    settled_cash=account_summary.available_funds or Decimal('0'),
                    unsettled_cash=Decimal('0'),
                    last_updated=datetime.now()
                )
            ]
            
            # Filter by currency if requested
            if currency:
                balances = [b for b in balances if b.currency.upper() == currency.upper()]
            
            return balances
            
        except Exception as e:
            logger.error(f"Error getting cash balances: {e}")
            return []
    
    async def get_portfolio_value(
        self,
        account_id: Optional[str] = None,
        include_positions: bool = True
    ) -> Dict[str, Any]:
        """
        Get total portfolio value and breakdown.
        
        Args:
            account_id: Specific account ID (optional)
            include_positions: Include detailed position breakdown
            
        Returns:
            Portfolio value information
        """
        try:
            logger.info(f"Getting portfolio value for account: {account_id or 'default'}")
            
            # Get account summary
            account_summary = await self.get_account_summary(account_id)
            if not account_summary:
                return {}
            
            portfolio_info = {
                'account_id': account_summary.account_id,
                'total_value': float(account_summary.net_liquidation or 0),
                'cash_value': float(account_summary.available_funds or 0),
                'currency': account_summary.currency,
                'last_updated': datetime.now().isoformat()
            }
            
            # Always include position metrics for the response model
            positions = await self.get_positions(account_id)
            position_value = sum(
                float(pos.market_value or 0) for pos in positions
            )
            unrealized_pnl = sum(
                float(pos.unrealized_pnl or 0) for pos in positions
            )
            
            portfolio_info.update({
                'position_value': position_value,
                'position_count': len(positions),
                'unrealized_pnl': unrealized_pnl,
                'realized_pnl': 0.0,  # TODO: Implement realized P&L tracking
            })
            
            if include_positions:
                portfolio_info['positions'] = [
                    {
                        'symbol': pos.symbol,
                        'quantity': pos.quantity,
                        'market_value': float(pos.market_value or 0),
                        'unrealized_pnl': float(pos.unrealized_pnl or 0)
                    }
                    for pos in positions
                ]
            
            return portfolio_info
            
        except Exception as e:
            logger.error(f"Error getting portfolio value: {e}")
            return {}
    
    async def calculate_day_pnl(
        self,
        account_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Calculate day P&L for the account.
        
        Args:
            account_id: Specific account ID (optional)
            
        Returns:
            Day P&L information
        """
        try:
            logger.info(f"Calculating day P&L for account: {account_id or 'default'}")
            
            positions = await self.get_positions(account_id)
            
            total_unrealized_pnl = sum(
                float(pos.unrealized_pnl or 0) for pos in positions
            )
            
            total_realized_pnl = sum(
                float(pos.realized_pnl or 0) for pos in positions
            )
            
            day_pnl = {
                'account_id': account_id or 'default',
                'unrealized_pnl': total_unrealized_pnl,
                'realized_pnl': total_realized_pnl,
                'total_pnl': total_unrealized_pnl + total_realized_pnl,
                'position_count': len(positions),
                'last_updated': datetime.now().isoformat()
            }
            
            return day_pnl
            
        except Exception as e:
            logger.error(f"Error calculating day P&L: {e}")
            return {}
    
    async def get_account_stats(self) -> Dict[str, Any]:
        """Get service statistics."""
        return {
            **self.stats,
            'cached_accounts': len(self.account_cache),
            'cached_positions': sum(len(positions) for positions in self.position_cache.values()),
            'last_account_update': self.last_account_update.isoformat() if self.last_account_update else None,
            'last_position_update': self.last_position_update.isoformat() if self.last_position_update else None
        }
    
    async def clear_cache(self, account_id: Optional[str] = None):
        """Clear cached data."""
        if account_id:
            cache_key = account_id
            if cache_key in self.account_cache:
                del self.account_cache[cache_key]
            if cache_key in self.position_cache:
                del self.position_cache[cache_key]
        else:
            self.account_cache.clear()
            self.position_cache.clear()
        
        logger.info(f"Cleared cache for account: {account_id or 'all'}")
    
    # Private methods
    
    def _convert_to_account_summary(self, account_info: AccountInfo) -> AccountSummary:
        """Convert AccountInfo to AccountSummary Pydantic model."""
        return AccountSummary(
            account_id=account_info.account_id,
            account_type=account_info.account_type,
            net_liquidation=account_info.net_liquidation,
            available_funds=account_info.available_funds,
            buying_power=account_info.buying_power,
            maintenance_margin=account_info.maintenance_margin,
            day_trades_remaining=account_info.day_trades_remaining,
            currency=account_info.currency,
            last_updated=account_info.last_updated
        )
    
    def _convert_to_position(self, position_info: PositionInfo) -> Position:
        """Convert PositionInfo to Position Pydantic model."""
        return Position(
            symbol=position_info.symbol,
            quantity=position_info.position,
            avg_cost=position_info.avg_cost,
            market_price=position_info.market_price,
            market_value=position_info.market_value,
            unrealized_pnl=position_info.unrealized_pnl,
            realized_pnl=position_info.realized_pnl,
            currency=position_info.currency,
            last_updated=position_info.last_updated
        )
    
    async def _get_mock_positions(self) -> List[PositionInfo]:
        """Generate mock positions for development."""
        # TODO: Replace with actual IBKR position requests
        mock_positions = [
            PositionInfo(
                symbol="AAPL",
                position=100,
                avg_cost=Decimal("220.50"),
                market_price=Decimal("225.75"),
                market_value=Decimal("22575.00"),
                unrealized_pnl=Decimal("525.00"),
                realized_pnl=Decimal("0.00")
            ),
            PositionInfo(
                symbol="GOOGL",
                position=50,
                avg_cost=Decimal("165.25"),
                market_price=Decimal("168.90"),
                market_value=Decimal("8445.00"),
                unrealized_pnl=Decimal("182.50"),
                realized_pnl=Decimal("0.00")
            ),
            PositionInfo(
                symbol="MSFT",
                position=-25,  # Short position
                avg_cost=Decimal("425.00"),
                market_price=Decimal("420.15"),
                market_value=Decimal("-10503.75"),
                unrealized_pnl=Decimal("121.25"),
                realized_pnl=Decimal("0.00")
            )
        ]
        
        return mock_positions
    
    async def get_orders(
        self,
        account_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Order]:
        """
        Get orders for account.
        
        Args:
            account_id: Specific account ID (optional)
            limit: Maximum number of orders
            offset: Offset for pagination
            
        Returns:
            List of orders
        """
        try:
            logger.info(f"Getting orders for account: {account_id or 'default'}")
            
            # TODO: Implement actual IBKR order retrieval
            # For now, return mock orders
            from api.v1.models.trading_models import OrderSide, OrderType, OrderStatus
            
            mock_orders = [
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
            
            # Apply pagination
            start_idx = offset
            end_idx = offset + limit
            
            return mock_orders[start_idx:end_idx]
            
        except Exception as e:
            self.stats['errors'] += 1
            logger.error(f"Error getting orders: {e}")
            raise
    
    async def refresh_account_data(self, account_id: Optional[str] = None):
        """
        Force refresh of all account data from IBKR.
        
        Args:
            account_id: Specific account ID (optional)
        """
        try:
            logger.info(f"Refreshing account data for: {account_id or 'default'}")
            
            # Clear cache to force refresh
            await self.clear_cache(account_id)
            
            # Force refresh account summary
            await self.get_account_summary(
                account_id=account_id,
                use_cache=False,
                force_refresh=True
            )
            
            # Force refresh positions
            await self.get_positions(
                account_id=account_id,
                use_cache=False,
                force_refresh=True
            )
            
            # Force refresh cash balances
            await self.get_cash_balances(account_id=account_id)
            
            logger.info(f"Account data refreshed for: {account_id or 'default'}")
            
        except Exception as e:
            self.stats['errors'] += 1
            logger.error(f"Error refreshing account data: {e}")
            raise
    
    def get_stats(self) -> Dict[str, Any]:
        """Get service statistics."""
        return self.stats.copy()


# Global service instance
account_service = AccountService()
