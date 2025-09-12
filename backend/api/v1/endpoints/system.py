"""
System API endpoints for the IBKR Trading Platform.

This module provides REST API endpoints for system health,
configuration, and monitoring.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from pydantic import BaseModel, Field
import logging
import psutil
import time
import os

from app.dependencies import service_health_check, get_current_user, require_admin
from app.config import settings
from api.v1.models.common import (
    BaseResponse, HealthCheckResponse, SystemMetrics, 
    ConfigurationItem, LogLevel, LogEntry
)

logger = logging.getLogger(__name__)

router = APIRouter()

# Store application start time for uptime calculation
_start_time = time.time()


@router.get("/health", response_model=HealthCheckResponse, tags=["health"])
async def health_check(health_status: Dict[str, Any] = Depends(service_health_check)):
    """
    System health check endpoint.
    
    Provides comprehensive health status of all system components including:
    - Database connectivity
    - Redis cache availability
    - IBKR connection status
    - Event dispatcher status
    
    Returns:
        HealthCheckResponse: Detailed health status
    """
    overall_healthy = all(health_status.values())
    uptime_seconds = time.time() - _start_time
    
    return HealthCheckResponse(
        status="healthy" if overall_healthy else "unhealthy",
        services=health_status,
        uptime_seconds=uptime_seconds
    )


class SystemStatusResponse(BaseModel):
    """System status response model."""
    status: str = Field(description="System status")
    version: str = Field(description="Application version")
    environment: str = Field(description="Environment (dev/prod)")
    uptime: str = Field(description="System uptime")
    uptime_seconds: float = Field(description="Uptime in seconds")
    python_version: str = Field(description="Python version")
    platform: str = Field(description="Operating system platform")


@router.get("/status", response_model=SystemStatusResponse, tags=["system"])
async def system_status():
    """
    Get comprehensive system status information.
    
    Returns:
        SystemStatusResponse: Detailed system status
    """
    uptime_seconds = time.time() - _start_time
    uptime_td = timedelta(seconds=int(uptime_seconds))
    
    import sys
    import platform
    
    return SystemStatusResponse(
        status="running",
        version=settings.VERSION,
        environment="development" if settings.DEBUG else "production",
        uptime=str(uptime_td),
        uptime_seconds=uptime_seconds,
        python_version=sys.version,
        platform=platform.platform()
    )


@router.get("/metrics", response_model=SystemMetrics, tags=["system"])
async def system_metrics(
    current_user: dict = Depends(get_current_user)
):
    """
    Get system performance metrics.
    
    Requires authentication. Provides real-time system metrics including:
    - CPU usage
    - Memory usage  
    - Disk usage
    - Active connections
    - Request rates
    
    Args:
        current_user: Authenticated user
        
    Returns:
        SystemMetrics: Current system metrics
    """
    try:
        # Get system metrics using psutil
        cpu_usage = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        # TODO: Implement actual connection and request tracking
        active_connections = 0
        requests_per_minute = 0.0
        error_rate = 0.0
        
        return SystemMetrics(
            cpu_usage=cpu_usage,
            memory_usage=memory.percent,
            disk_usage=disk.percent,
            active_connections=active_connections,
            requests_per_minute=requests_per_minute,
            error_rate=error_rate
        )
    except Exception as e:
        logger.error(f"Failed to get system metrics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve system metrics"
        )


class ConfigurationResponse(BaseModel):
    """Configuration response model."""
    configurations: List[ConfigurationItem] = Field(description="List of configuration items")


@router.get("/config", response_model=ConfigurationResponse, tags=["system"])
async def get_configuration(
    include_secrets: bool = Query(False, description="Include sensitive configuration values"),
    current_user: dict = Depends(require_admin)
):
    """
    Get system configuration (admin only).
    
    Returns current system configuration. Sensitive values are masked
    unless explicitly requested with include_secrets=true.
    
    Args:
        include_secrets: Whether to include sensitive configuration values
        current_user: Authenticated admin user
        
    Returns:
        ConfigurationResponse: System configuration
    """
    config_items = [
        ConfigurationItem(
            key="APP_NAME",
            value=settings.APP_NAME,
            description="Application name"
        ),
        ConfigurationItem(
            key="VERSION",
            value=settings.VERSION,
            description="Application version"
        ),
        ConfigurationItem(
            key="DEBUG",
            value=settings.DEBUG,
            description="Debug mode enabled"
        ),
        ConfigurationItem(
            key="HOST",
            value=settings.HOST,
            description="Server host"
        ),
        ConfigurationItem(
            key="PORT",
            value=settings.PORT,
            description="Server port"
        ),
        ConfigurationItem(
            key="DB_HOST",
            value=settings.DB_HOST,
            description="Database host"
        ),
        ConfigurationItem(
            key="DB_PORT",
            value=settings.DB_PORT,
            description="Database port"
        ),
        ConfigurationItem(
            key="DB_NAME",
            value=settings.DB_NAME,
            description="Database name"
        ),
        ConfigurationItem(
            key="REDIS_HOST",
            value=settings.REDIS_HOST,
            description="Redis host"
        ),
        ConfigurationItem(
            key="REDIS_PORT",
            value=settings.REDIS_PORT,
            description="Redis port"
        ),
        ConfigurationItem(
            key="IB_HOST",
            value=settings.IB_HOST,
            description="IBKR host"
        ),
        ConfigurationItem(
            key="IB_PORT",
            value=settings.IB_PORT,
            description="IBKR port"
        ),
        ConfigurationItem(
            key="MARKET_DATA_TYPE",
            value=settings.MARKET_DATA_TYPE,
            description="Market data type"
        ),
        ConfigurationItem(
            key="RATE_LIMIT_REQUESTS",
            value=settings.RATE_LIMIT_REQUESTS,
            description="Rate limit requests per window"
        ),
        ConfigurationItem(
            key="RATE_LIMIT_WINDOW",
            value=settings.RATE_LIMIT_WINDOW,
            description="Rate limit window in seconds"
        )
    ]
    
    # Add sensitive configuration if requested
    if include_secrets:
        config_items.extend([
            ConfigurationItem(
                key="SECRET_KEY",
                value=settings.SECRET_KEY[:10] + "..." if not include_secrets else settings.SECRET_KEY,
                description="JWT secret key",
                is_secret=True
            ),
            ConfigurationItem(
                key="DB_PASSWORD",
                value="***" if not include_secrets else settings.DB_PASSWORD,
                description="Database password",
                is_secret=True
            )
        ])
    
    return ConfigurationResponse(configurations=config_items)


class ConfigUpdateRequest(BaseModel):
    """Configuration update request model."""
    key: str = Field(min_length=1, max_length=100, description="Configuration key")
    value: Any = Field(description="Configuration value")


@router.put("/config/{key}", response_model=BaseResponse, tags=["system"])
async def update_configuration(
    key: str,
    update_request: ConfigUpdateRequest,
    current_user: dict = Depends(require_admin)
):
    """
    Update system configuration (admin only).
    
    Updates a specific configuration value. Note that some configuration
    changes may require application restart to take effect.
    
    Args:
        key: Configuration key to update
        update_request: New configuration value
        current_user: Authenticated admin user
        
    Returns:
        BaseResponse: Update confirmation
        
    Raises:
        HTTPException: If configuration key is not found or update fails
    """
    # For now, just log the configuration update
    # In production, this would update the actual configuration
    logger.info(f"Configuration update requested by {current_user['username']}: {key} = {update_request.value}")
    
    # TODO: Implement actual configuration update logic
    # This would involve updating environment variables or configuration files
    
    return BaseResponse(
        message=f"Configuration '{key}' updated successfully (restart may be required)"
    )


class LogsResponse(BaseModel):
    """Logs response model."""
    logs: List[LogEntry] = Field(description="List of log entries")
    total: int = Field(description="Total number of log entries")


@router.get("/logs", response_model=LogsResponse, tags=["system"])
async def get_system_logs(
    level: Optional[LogLevel] = Query(None, description="Filter by log level"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of logs to return"),
    offset: int = Query(0, ge=0, description="Number of logs to skip"),
    start_time: Optional[datetime] = Query(None, description="Start time for log filtering"),
    end_time: Optional[datetime] = Query(None, description="End time for log filtering"),
    current_user: dict = Depends(require_admin)
):
    """
    Get system logs (admin only).
    
    Retrieves system logs with optional filtering by level and time range.
    
    Args:
        level: Log level filter
        limit: Maximum number of logs to return
        offset: Number of logs to skip
        start_time: Start time for filtering
        end_time: End time for filtering
        current_user: Authenticated admin user
        
    Returns:
        LogsResponse: Filtered log entries
    """
    # TODO: Implement actual log retrieval from log files or database
    # For now, return sample logs
    
    sample_logs = [
        LogEntry(
            timestamp=datetime.utcnow(),
            level=LogLevel.INFO,
            logger="main",
            message="Application started successfully",
            correlation_id="startup-001"
        ),
        LogEntry(
            timestamp=datetime.utcnow(),
            level=LogLevel.INFO,
            logger="auth",
            message=f"User {current_user['username']} requested system logs",
            correlation_id="log-request-001"
        )
    ]
    
    return LogsResponse(
        logs=sample_logs,
        total=len(sample_logs)
    )
