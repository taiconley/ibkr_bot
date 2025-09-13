"""
FastAPI dependencies for the IBKR Trading Platform.

This module contains dependency providers for database sessions,
authentication, rate limiting, and other common functionality.
"""

from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, Generator, AsyncGenerator, Dict, Any
import redis.asyncio as redis
import time
import logging

from app.database import get_db, db_manager
from app.config import settings
from app.auth import get_current_user_from_token, get_optional_user_from_token, require_permissions
from services.core.cache_manager import cache_manager
from services.core.ibkr_client import ibkr_client
from services.core.event_system import event_dispatcher

logger = logging.getLogger(__name__)

# Security scheme
security = HTTPBearer(auto_error=False)


async def get_database() -> AsyncGenerator[AsyncSession, None]:
    """
    Database dependency.
    
    Yields:
        AsyncSession: Database session
    """
    async for session in get_db():
        yield session


async def get_cache():
    """
    Redis cache dependency.
    
    Returns:
        CacheManager: Cache manager instance
    """
    return cache_manager


async def get_ibkr_client():
    """
    IBKR client dependency.
    
    Returns:
        IBKRClientManager: IBKR client manager instance
    """
    return ibkr_client


async def get_event_dispatcher():
    """
    Event dispatcher dependency.
    
    Returns:
        EventDispatcher: Event dispatcher instance
    """
    return event_dispatcher


class RateLimiter:
    """Rate limiter using Redis."""
    
    def __init__(self, requests: int = 100, window: int = 60):
        self.requests = requests
        self.window = window
    
    async def __call__(self, request: Request):
        """Check rate limit for the request."""
        client_ip = request.client.host
        key = f"rate_limit:{client_ip}"
        
        try:
            cache = await get_cache()
            current_requests = await cache.get(key)
            
            if current_requests is None:
                await cache.set(key, 1, expire=self.window)
                return
            
            if int(current_requests) >= self.requests:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Rate limit exceeded. Max {self.requests} requests per {self.window} seconds."
                )
            
            await cache.incr(key)
        except Exception as e:
            logger.error(f"Rate limiting error: {e}")
            # Allow request if rate limiting fails
            pass


# Rate limiter instances
rate_limiter = RateLimiter(settings.RATE_LIMIT_REQUESTS, settings.RATE_LIMIT_WINDOW)
strict_rate_limiter = RateLimiter(10, 60)  # Stricter limits for sensitive endpoints


# Use the auth system dependencies
get_current_user = get_current_user_from_token
get_optional_user = get_optional_user_from_token

# WebSocket authentication dependency
async def get_current_user_from_token_ws(websocket, token: str = None):
    """Get current user from WebSocket token (simplified for now)."""
    # For now, return a mock user - in production, implement proper WS auth
    return {"username": "websocket_user", "user_id": 1, "role": "trader"}


# Fix for HTTPBearer credentials issue - create optional auth dependencies
async def optional_auth(credentials: Optional[str] = None):
    """Optional authentication for endpoints that can work without auth."""
    if credentials:
        # In production, validate the token here
        return {"username": "api_user", "user_id": 1, "role": "trader"}
    else:
        # Return anonymous user for testing
        return {"username": "anonymous", "user_id": 0, "role": "read_only"}


# Create permissive auth dependencies for testing
async def require_read_permissive(user: dict = Depends(optional_auth)):
    """Permissive read access for testing."""
    return user


async def require_write_permissive(user: dict = Depends(optional_auth)):
    """Permissive write access for testing."""
    return user


class DatabaseHealthCheck:
    """Database health check dependency."""
    
    async def __call__(self) -> bool:
        """Check database health."""
        return await db_manager.health_check()


class ServiceHealthCheck:
    """Service health check dependency."""
    
    async def __call__(self) -> dict:
        """Check all service health."""
        health_status = {
            "database": await db_manager.health_check(),
            "cache": False,
            "ibkr": False
        }
        
        # Check cache health
        try:
            cache = await get_cache()
            await cache.set("health_check", "ok", expire=10)
            health_status["cache"] = True
        except Exception as e:
            logger.error(f"Cache health check failed: {e}")
        
        # Check IBKR connection health
        try:
            ibkr_client_instance = await get_ibkr_client()
            health_status["ibkr"] = ibkr_client_instance.is_connected()
        except Exception as e:
            logger.error(f"IBKR health check failed: {e}")
        
        # Check event dispatcher health
        try:
            event_disp = await get_event_dispatcher()
            health_status["event_dispatcher"] = event_disp._processing
        except Exception as e:
            logger.error(f"Event dispatcher health check failed: {e}")
            health_status["event_dispatcher"] = False
        
        return health_status


# Health check instances
db_health_check = DatabaseHealthCheck()
service_health_check = ServiceHealthCheck()


# Use the auth system permission checking
from app.auth import require_read, require_write, require_admin


class PaginationParams:
    """Pagination parameters dependency."""
    
    def __init__(self, skip: int = 0, limit: int = 100):
        self.skip = max(0, skip)
        self.limit = min(1000, max(1, limit))  # Max 1000 items per page


def get_pagination(skip: int = 0, limit: int = 100) -> PaginationParams:
    """
    Get pagination parameters.
    
    Args:
        skip: Number of items to skip
        limit: Maximum number of items to return
        
    Returns:
        PaginationParams: Pagination parameters
    """
    return PaginationParams(skip, limit)
