"""
Account API endpoints for the IBKR Trading Platform.

This module provides REST API endpoints for account management,
including account summaries, positions, orders, and portfolio information.
"""

from datetime import datetime
from typing import List, Dict, Any, Optional
import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse

from app.dependencies import get_current_user, require_read, require_write, require_read_permissive, require_write_permissive
from api.v1.models.common import BaseResponse, ErrorResponse
from api.v1.models.trading_models import (
    AccountSummary, Position, Order, CashBalance, 
    PortfolioValue, AccountRequest, PositionRequest
)
from services.trading.account_service import account_service
from services.core.ibkr_client import ibkr_client

logger = logging.getLogger(__name__)

router = APIRouter()


# Account Summary Endpoints

@router.get("/summary", response_model=AccountSummary)
async def get_account_summary(
    account_id: Optional[str] = Query(None, description="Account ID (optional)"),
    use_cache: bool = Query(True, description="Use cached data"),
    force_refresh: bool = Query(False, description="Force refresh from IBKR"),
    current_user=Depends(require_read_permissive)
) -> AccountSummary:
    """
    Get account summary information.
    
    Returns comprehensive account information including net liquidation,
    available funds, buying power, and other key metrics.
    """
    try:
        logger.info(f"Account summary request for account: {account_id or 'default'} by user {current_user.get('username', 'unknown')}")
        
        account_summary = await account_service.get_account_summary(
            account_id=account_id,
            use_cache=use_cache,
            force_refresh=force_refresh
        )
        
        if not account_summary:
            raise HTTPException(
                status_code=404, 
                detail="Account information not available"
            )
        
        return account_summary
        
    except ConnectionError as e:
        logger.error(f"Connection error getting account summary: {e}")
        raise HTTPException(
            status_code=503, 
            detail="Account service temporarily unavailable"
        )
    except Exception as e:
        logger.error(f"Error getting account summary: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/positions", response_model=List[Position])
async def get_positions(
    account_id: Optional[str] = Query(None, description="Account ID (optional)"),
    symbol: Optional[str] = Query(None, description="Filter by symbol"),
    status: Optional[str] = Query(None, description="Filter by position status"),
    use_cache: bool = Query(True, description="Use cached data"),
    force_refresh: bool = Query(False, description="Force refresh from IBKR"),
    current_user=Depends(require_read_permissive)
) -> List[Position]:
    """
    Get account positions.
    
    Returns all positions for the account with optional filtering
    by symbol or status.
    """
    try:
        logger.info(f"Positions request for account: {account_id or 'default'}")
        
        positions = await account_service.get_positions(
            account_id=account_id,
            use_cache=use_cache,
            force_refresh=force_refresh
        )
        
        # Apply filters
        if symbol:
            positions = [pos for pos in positions if pos.symbol.upper() == symbol.upper()]
        
        if status:
            positions = [pos for pos in positions if pos.status == status]
        
        return positions
        
    except ConnectionError as e:
        logger.error(f"Connection error getting positions: {e}")
        raise HTTPException(
            status_code=503, 
            detail="Account service temporarily unavailable"
        )
    except Exception as e:
        logger.error(f"Error getting positions: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/orders", response_model=List[Order])
async def get_orders(
    account_id: Optional[str] = Query(None, description="Account ID (optional)"),
    symbol: Optional[str] = Query(None, description="Filter by symbol"),
    status: Optional[str] = Query(None, description="Filter by order status"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of orders"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    current_user=Depends(require_read_permissive)
) -> List[Order]:
    """
    Get account orders.
    
    Returns orders for the account with optional filtering
    and pagination support.
    """
    try:
        logger.info(f"Orders request for account: {account_id or 'default'}")
        
        orders = await account_service.get_orders(
            account_id=account_id,
            limit=limit,
            offset=offset
        )
        
        # Apply filters
        if symbol:
            orders = [order for order in orders if order.symbol.upper() == symbol.upper()]
        
        if status:
            orders = [order for order in orders if order.status == status]
        
        return orders
        
    except ConnectionError as e:
        logger.error(f"Connection error getting orders: {e}")
        raise HTTPException(
            status_code=503, 
            detail="Account service temporarily unavailable"
        )
    except Exception as e:
        logger.error(f"Error getting orders: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/cash-balances", response_model=List[CashBalance])
async def get_cash_balances(
    account_id: Optional[str] = Query(None, description="Account ID (optional)"),
    currency: Optional[str] = Query(None, description="Filter by currency"),
    current_user=Depends(require_read_permissive)
) -> List[CashBalance]:
    """
    Get cash balances by currency.
    
    Returns cash balances for all currencies or filtered by
    specific currency.
    """
    try:
        logger.info(f"Cash balances request for account: {account_id or 'default'}")
        
        balances = await account_service.get_cash_balances(
            account_id=account_id
        )
        
        # Apply currency filter
        if currency:
            balances = [bal for bal in balances if bal.currency.upper() == currency.upper()]
        
        return balances
        
    except ConnectionError as e:
        logger.error(f"Connection error getting cash balances: {e}")
        raise HTTPException(
            status_code=503, 
            detail="Account service temporarily unavailable"
        )
    except Exception as e:
        logger.error(f"Error getting cash balances: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/portfolio-value", response_model=PortfolioValue)
async def get_portfolio_value(
    account_id: Optional[str] = Query(None, description="Account ID (optional)"),
    include_details: bool = Query(False, description="Include detailed breakdown"),
    current_user=Depends(require_read_permissive)
) -> PortfolioValue:
    """
    Get total portfolio value.
    
    Returns total portfolio value with optional detailed breakdown
    by asset class and currency.
    """
    try:
        logger.info(f"Portfolio value request for account: {account_id or 'default'}")
        
        portfolio_value = await account_service.get_portfolio_value(
            account_id=account_id,
            include_positions=include_details
        )
        
        if not portfolio_value:
            raise HTTPException(
                status_code=404, 
                detail="Portfolio value not available"
            )
        
        return portfolio_value
        
    except ConnectionError as e:
        logger.error(f"Connection error getting portfolio value: {e}")
        raise HTTPException(
            status_code=503, 
            detail="Account service temporarily unavailable"
        )
    except Exception as e:
        logger.error(f"Error getting portfolio value: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Account Management Endpoints

@router.post("/refresh", response_model=BaseResponse)
async def refresh_account_data(
    account_id: Optional[str] = Query(None, description="Account ID (optional)"),
    current_user=Depends(require_write_permissive)
) -> BaseResponse:
    """
    Refresh account data from IBKR.
    
    Forces a refresh of all account data including summary,
    positions, and cash balances.
    """
    try:
        logger.info(f"Refreshing account data for: {account_id or 'default'}")
        
        # Force refresh all account data
        await account_service.refresh_account_data(account_id=account_id)
        
        return BaseResponse(
            success=True,
            message=f"Account data refreshed for {account_id or 'default'}"
        )
        
    except ConnectionError as e:
        logger.error(f"Connection error refreshing account data: {e}")
        raise HTTPException(
            status_code=503, 
            detail="Account service temporarily unavailable"
        )
    except Exception as e:
        logger.error(f"Error refreshing account data: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/health", response_model=Dict[str, Any])
async def get_account_service_health() -> Dict[str, Any]:
    """
    Get account service health status.
    
    Returns health information about the account service including
    connection status, cache statistics, and recent activity.
    """
    try:
        # Get IBKR connection status
        ibkr_healthy = await ibkr_client.health_check()
        
        # Get service statistics
        stats = account_service.get_stats()
        
        # Calculate cache hit rate
        total_requests = stats.get('cache_hits', 0) + stats.get('cache_misses', 0)
        cache_hit_rate = (
            stats.get('cache_hits', 0) / total_requests 
            if total_requests > 0 else 0
        )
        
        return {
            "status": "healthy" if ibkr_healthy else "degraded",
            "ibkr_connection": ibkr_healthy,
            "account_service": True,
            "cache_hit_rate": cache_hit_rate,
            "statistics": stats,
            "last_update": stats.get('last_update'),
            "uptime_seconds": (
                (datetime.now() - stats.get('start_time')).total_seconds()
                if stats.get('start_time') else None
            )
        }
        
    except Exception as e:
        logger.error(f"Error getting account service health: {e}")
        return {
            "status": "unhealthy",
            "error": str(e),
            "ibkr_connection": False,
            "account_service": False
        }
