"""
Trading models for the IBKR Trading Platform API.

This module contains Pydantic models for trading-related API requests and responses.
"""

from datetime import datetime
from typing import Dict, Any, Optional
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field


class AccountType(str, Enum):
    """Account types."""
    PAPER = "PAPER"
    LIVE = "LIVE"


class AccountSummary(BaseModel):
    """Account summary information."""
    account_id: str = Field(..., description="Account identifier")
    account_type: AccountType = Field(AccountType.PAPER, description="Account type")
    net_liquidation: Optional[Decimal] = Field(None, description="Net liquidation value")
    available_funds: Optional[Decimal] = Field(None, description="Available funds")
    buying_power: Optional[Decimal] = Field(None, description="Buying power")
    maintenance_margin: Optional[Decimal] = Field(None, description="Maintenance margin")
    day_trades_remaining: Optional[int] = Field(None, description="Day trades remaining")
    currency: str = Field("USD", description="Base currency")
    last_updated: datetime = Field(..., description="Last update timestamp")


class Position(BaseModel):
    """Position information."""
    symbol: str = Field(..., description="Symbol")
    quantity: int = Field(..., description="Position quantity")
    avg_cost: Decimal = Field(..., description="Average cost")
    market_price: Optional[Decimal] = Field(None, description="Current market price")
    market_value: Optional[Decimal] = Field(None, description="Current market value")
    unrealized_pnl: Optional[Decimal] = Field(None, description="Unrealized P&L")
    realized_pnl: Optional[Decimal] = Field(None, description="Realized P&L")
    currency: str = Field("USD", description="Currency")
    last_updated: datetime = Field(..., description="Last update timestamp")


class OrderStatus(str, Enum):
    """Order status types."""
    PENDING = "pending"
    SUBMITTED = "submitted"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class OrderType(str, Enum):
    """Order types."""
    MARKET = "MKT"
    LIMIT = "LMT"
    STOP = "STP"
    STOP_LIMIT = "STP_LMT"


class OrderSide(str, Enum):
    """Order sides."""
    BUY = "BUY"
    SELL = "SELL"


class Order(BaseModel):
    """Order information."""
    order_id: Optional[int] = Field(None, description="Order ID")
    symbol: str = Field(..., description="Symbol")
    side: OrderSide = Field(..., description="Order side")
    order_type: OrderType = Field(..., description="Order type")
    quantity: int = Field(..., description="Order quantity")
    price: Optional[Decimal] = Field(None, description="Order price")
    stop_price: Optional[Decimal] = Field(None, description="Stop price")
    status: OrderStatus = Field(OrderStatus.PENDING, description="Order status")
    filled_quantity: int = Field(0, description="Filled quantity")
    avg_fill_price: Optional[Decimal] = Field(None, description="Average fill price")
    commission: Optional[Decimal] = Field(None, description="Commission")
    timestamp: datetime = Field(..., description="Order timestamp")


class CashBalance(BaseModel):
    """Cash balance information."""
    currency: str = Field(..., description="Currency")
    cash_balance: Decimal = Field(..., description="Cash balance")
    settled_cash: Decimal = Field(..., description="Settled cash")
    unsettled_cash: Decimal = Field(0, description="Unsettled cash")
    last_updated: datetime = Field(..., description="Last update timestamp")


class TradingRequest(BaseModel):
    """Request model for trading operations (placeholder)."""
    strategy_id: int
    parameters: Dict[str, Any] = {}


class PortfolioValue(BaseModel):
    """Portfolio value information."""
    total_value: Decimal = Field(..., description="Total portfolio value")
    cash_value: Decimal = Field(..., description="Cash value")
    position_value: Decimal = Field(..., description="Position value")
    unrealized_pnl: Decimal = Field(..., description="Unrealized P&L")
    realized_pnl: Decimal = Field(..., description="Realized P&L")
    currency: str = Field("USD", description="Base currency")
    position_count: int = Field(..., description="Number of positions")
    last_updated: datetime = Field(..., description="Last update timestamp")
    details: Optional[Dict[str, Any]] = Field(None, description="Detailed breakdown")


class AccountRequest(BaseModel):
    """Request model for account operations."""
    account_id: Optional[str] = Field(None, description="Account ID")
    include_details: bool = Field(False, description="Include detailed information")


class PositionRequest(BaseModel):
    """Request model for position operations."""
    account_id: Optional[str] = Field(None, description="Account ID")
    symbol: Optional[str] = Field(None, description="Filter by symbol")
    status: Optional[str] = Field(None, description="Filter by status")


class TradingResponse(BaseModel):
    """Response model for trading data (placeholder)."""
    deployment_id: int
    strategy_id: int
    status: str
