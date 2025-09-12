"""
Data API endpoints for historical and live market data.

This module provides REST API endpoints for accessing market data,
including historical bars, real-time quotes, and data management operations.
"""

from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from fastapi.responses import JSONResponse

from app.dependencies import get_current_user, require_read, require_write, require_admin
from api.v1.models.common import BaseResponse, ErrorResponse
from api.v1.models.data_models import (
    HistoricalDataRequest, HistoricalDataResponse,
    BulkHistoricalDataRequest, BulkHistoricalDataResponse,
    DataRangeRequest, DataRangeInfo,
    SubscriptionRequest, SubscriptionResponse,
    QuoteData, LiveDataMessage,
    DataExportRequest, DataExportResponse,
    DataImportRequest, DataImportResponse,
    DataServiceHealth, BarSize, DataType
)
from services.data.historical_data_service import historical_data_service
from services.core.cache_manager import cache_manager
from services.core.ibkr_client import ibkr_client
from services.core.event_system import event_dispatcher, emit_data_updated

logger = logging.getLogger(__name__)

router = APIRouter()


# Historical Data Endpoints

@router.post("/historical", response_model=HistoricalDataResponse)
async def get_historical_data(
    request: HistoricalDataRequest,
    current_user=Depends(require_read)
) -> HistoricalDataResponse:
    """
    Get historical market data for a symbol.
    
    Fetches historical bars for the specified symbol and date range.
    Data is cached for improved performance and automatically fetched
    from IBKR if not available locally.
    """
    try:
        logger.info(f"Historical data request for {request.symbol} by user {current_user.get('username', 'unknown')}")
        
        # Fetch historical data
        bars = await historical_data_service.fetch_historical_bars(
            symbol=request.symbol,
            start_date=request.start_date,
            end_date=request.end_date,
            bar_size=request.bar_size.value,
            data_type=request.data_type.value,
            use_cache=request.use_cache,
            force_refresh=request.force_refresh
        )
        
        # Determine actual date range
        actual_start = min(bar.timestamp for bar in bars) if bars else request.start_date
        actual_end = max(bar.timestamp for bar in bars) if bars else request.end_date
        
        # Check if data came from cache
        from_cache = not request.force_refresh and request.use_cache
        
        # Emit data updated event
        await emit_data_updated(
            event_dispatcher,
            request.symbol,
            request.data_type.value,
            len(bars)
        )
        
        return HistoricalDataResponse(
            symbol=request.symbol,
            bars=bars,
            bar_size=request.bar_size.value,
            data_type=request.data_type.value,
            start_date=actual_start,
            end_date=actual_end,
            total_bars=len(bars),
            from_cache=from_cache,
            data_gaps=[]  # TODO: Implement gap detection
        )
        
    except ValueError as e:
        logger.warning(f"Invalid request for historical data: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except ConnectionError as e:
        logger.error(f"Connection error fetching historical data: {e}")
        raise HTTPException(status_code=503, detail="Data service temporarily unavailable")
    except Exception as e:
        logger.error(f"Error fetching historical data: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/historical/bulk", response_model=BulkHistoricalDataResponse)
async def get_bulk_historical_data(
    request: BulkHistoricalDataRequest,
    background_tasks: BackgroundTasks,
    current_user=Depends(require_read)
) -> BulkHistoricalDataResponse:
    """
    Get historical data for multiple symbols concurrently.
    
    Efficiently fetches historical data for multiple symbols using
    concurrent requests with configurable limits.
    """
    try:
        start_time = datetime.now()
        
        logger.info(f"Bulk historical data request for {len(request.symbols)} symbols by user {current_user.get('username', 'unknown')}")
        
        # Fetch data for all symbols
        results = await historical_data_service.bulk_fetch_historical_data(
            symbols=request.symbols,
            start_date=request.start_date,
            end_date=request.end_date,
            bar_size=request.bar_size.value,
            data_type=request.data_type.value,
            max_concurrent=request.max_concurrent
        )
        
        # Process results
        data = {}
        successful_symbols = []
        failed_symbols = []
        total_bars = 0
        
        for symbol, bars in results.items():
            if bars:
                successful_symbols.append(symbol)
                total_bars += len(bars)
                
                # Create response for this symbol
                actual_start = min(bar.timestamp for bar in bars) if bars else request.start_date
                actual_end = max(bar.timestamp for bar in bars) if bars else request.end_date
                
                data[symbol] = HistoricalDataResponse(
                    symbol=symbol,
                    bars=bars,
                    bar_size=request.bar_size.value,
                    data_type=request.data_type.value,
                    start_date=actual_start,
                    end_date=actual_end,
                    total_bars=len(bars),
                    from_cache=True,  # Simplified for bulk requests
                    data_gaps=[]
                )
            else:
                failed_symbols.append(symbol)
        
        processing_time = (datetime.now() - start_time).total_seconds()
        
        # Emit bulk data event in background
        background_tasks.add_task(
            emit_data_updated,
            event_dispatcher,
            f"bulk:{len(request.symbols)}",
            request.data_type.value,
            total_bars
        )
        
        return BulkHistoricalDataResponse(
            data=data,
            successful_symbols=successful_symbols,
            failed_symbols=failed_symbols,
            total_bars=total_bars,
            processing_time_seconds=processing_time
        )
        
    except Exception as e:
        logger.error(f"Error in bulk historical data request: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/range", response_model=DataRangeInfo)
async def get_data_range(
    request: DataRangeRequest,
    current_user=Depends(require_read)
) -> DataRangeInfo:
    """
    Get available data range information for a symbol.
    
    Returns information about the earliest and latest available data,
    total number of bars, and any detected gaps in the data.
    """
    try:
        logger.info(f"Data range request for {request.symbol}")
        
        # Get data range from service
        data_range = await historical_data_service.get_available_data_range(
            symbol=request.symbol,
            bar_size=request.bar_size.value,
            data_type=request.data_type.value
        )
        
        if not data_range:
            return DataRangeInfo(
                symbol=request.symbol,
                bar_size=request.bar_size.value,
                data_type=request.data_type.value,
                start_date=None,
                end_date=None,
                total_bars=0,
                data_gaps=[],
                last_updated=None
            )
        
        # Convert gaps to the expected format
        gaps = []
        if data_range.gaps:
            gaps = [
                {"start": gap[0], "end": gap[1]}
                for gap in data_range.gaps
            ]
        
        return DataRangeInfo(
            symbol=request.symbol,
            bar_size=request.bar_size.value,
            data_type=request.data_type.value,
            start_date=data_range.start_date,
            end_date=data_range.end_date,
            total_bars=data_range.bar_count,
            data_gaps=gaps,
            last_updated=datetime.now()  # Simplified
        )
        
    except Exception as e:
        logger.error(f"Error getting data range for {request.symbol}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Live Data Endpoints

@router.post("/subscribe", response_model=SubscriptionResponse)
async def subscribe_to_live_data(
    request: SubscriptionRequest,
    current_user=Depends(require_read)
) -> SubscriptionResponse:
    """
    Subscribe to live market data for symbols.
    
    Creates a WebSocket subscription for real-time market data updates.
    Returns a subscription ID and WebSocket URL for receiving data.
    """
    try:
        logger.info(f"Live data subscription request for {len(request.symbols)} symbols")
        
        # TODO: Implement actual WebSocket subscription logic
        # For now, return a mock response
        
        subscription_id = f"sub_{hash(''.join(request.symbols))}_{datetime.now().timestamp()}"
        websocket_url = f"ws://localhost:8082/ws/data/{subscription_id}"
        
        return SubscriptionResponse(
            subscription_id=subscription_id,
            subscribed_symbols=request.symbols,
            failed_symbols=[],
            websocket_url=websocket_url
        )
        
    except Exception as e:
        logger.error(f"Error creating live data subscription: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/subscribe/{subscription_id}", response_model=BaseResponse)
async def unsubscribe_from_live_data(
    subscription_id: str,
    current_user=Depends(require_read)
) -> BaseResponse:
    """
    Unsubscribe from live market data.
    
    Cancels an existing WebSocket subscription for real-time data.
    """
    try:
        logger.info(f"Unsubscribing from live data: {subscription_id}")
        
        # TODO: Implement actual unsubscription logic
        
        return BaseResponse(
            success=True,
            message=f"Successfully unsubscribed from {subscription_id}"
        )
        
    except Exception as e:
        logger.error(f"Error unsubscribing from live data: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Data Management Endpoints

@router.post("/export", response_model=DataExportResponse)
async def export_historical_data(
    request: DataExportRequest,
    background_tasks: BackgroundTasks,
    current_user=Depends(require_write)
) -> DataExportResponse:
    """
    Export historical data to file.
    
    Creates a downloadable file containing historical data for the
    specified symbols and date range in the requested format.
    """
    try:
        logger.info(f"Data export request for {len(request.symbols)} symbols")
        
        # TODO: Implement actual data export logic
        # For now, return a mock response
        
        export_id = f"export_{hash(''.join(request.symbols))}_{datetime.now().timestamp()}"
        download_url = f"http://localhost:8082/api/v1/data/download/{export_id}"
        
        # Schedule export in background
        # background_tasks.add_task(process_data_export, export_id, request)
        
        return DataExportResponse(
            export_id=export_id,
            download_url=download_url,
            file_size_bytes=1024000,  # Mock size
            record_count=1000,  # Mock count
            expires_at=datetime.now() + timedelta(hours=24)
        )
        
    except Exception as e:
        logger.error(f"Error creating data export: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/import", response_model=DataImportResponse)
async def import_historical_data(
    request: DataImportRequest,
    background_tasks: BackgroundTasks,
    current_user=Depends(require_admin)
) -> DataImportResponse:
    """
    Import historical data from file.
    
    Imports historical data from an external file into the database.
    Supports CSV, JSON, and Parquet formats with data validation.
    """
    try:
        logger.info(f"Data import request from {request.file_url}")
        
        # TODO: Implement actual data import logic
        # For now, return a mock response
        
        import_id = f"import_{hash(request.file_url)}_{datetime.now().timestamp()}"
        
        # Schedule import in background
        # background_tasks.add_task(process_data_import, import_id, request)
        
        return DataImportResponse(
            import_id=import_id,
            status="processing",
            records_processed=0,
            records_imported=0,
            records_skipped=0,
            errors=[]
        )
        
    except Exception as e:
        logger.error(f"Error creating data import: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Cache Management Endpoints

@router.delete("/cache/{symbol}", response_model=BaseResponse)
async def clear_symbol_cache(
    symbol: str,
    current_user=Depends(require_write)
) -> BaseResponse:
    """
    Clear cache for a specific symbol.
    
    Removes all cached data for the specified symbol, forcing
    fresh data retrieval on the next request.
    """
    try:
        logger.info(f"Clearing cache for symbol: {symbol}")
        
        # Clear cache with pattern matching
        pattern = f"historical:{symbol}:*"
        cleared_count = await cache_manager.clear_pattern(pattern)
        
        return BaseResponse(
            success=True,
            message=f"Cleared {cleared_count} cache entries for {symbol}"
        )
        
    except Exception as e:
        logger.error(f"Error clearing cache for {symbol}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/cache", response_model=BaseResponse)
async def clear_all_cache(
    current_user=Depends(require_admin)
) -> BaseResponse:
    """
    Clear all data cache.
    
    Removes all cached market data, forcing fresh data retrieval
    for all subsequent requests.
    """
    try:
        logger.info("Clearing all data cache")
        
        # Clear all historical data cache
        cleared_count = await cache_manager.clear_pattern("historical:*")
        
        return BaseResponse(
            success=True,
            message=f"Cleared {cleared_count} cache entries"
        )
        
    except Exception as e:
        logger.error(f"Error clearing all cache: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


# System Status Endpoints

@router.get("/health", response_model=DataServiceHealth)
async def get_data_service_health() -> DataServiceHealth:
    """
    Get health status of data services.
    
    Returns the operational status of all data-related services
    including historical data, live data, cache, and connections.
    """
    try:
        # Check service health
        cache_healthy = await cache_manager.health_check()
        ibkr_healthy = await ibkr_client.health_check()
        
        # Get cache statistics
        cache_stats = await cache_manager.get_stats()
        hit_rate = cache_stats.get("local_stats", {}).get("hit_rate", 0)
        
        return DataServiceHealth(
            historical_data_service=True,  # Service is always available
            live_data_service=True,  # TODO: Check actual live data service
            cache_service=cache_healthy,
            database_connection=True,  # TODO: Check database health
            ibkr_connection=ibkr_healthy,
            active_subscriptions=0,  # TODO: Get actual subscription count
            cache_hit_rate=hit_rate,
            last_data_update=datetime.now()  # TODO: Track actual last update
        )
        
    except Exception as e:
        logger.error(f"Error getting data service health: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Utility Endpoints

@router.get("/symbols", response_model=List[str])
async def get_available_symbols(
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    search: Optional[str] = Query(None, min_length=1, max_length=10),
    current_user=Depends(require_read)
) -> List[str]:
    """
    Get list of available symbols.
    
    Returns a paginated list of symbols that have data available
    in the system, with optional search filtering.
    """
    try:
        # TODO: Implement actual symbol retrieval from database
        # For now, return mock symbols
        
        mock_symbols = [
            "AAPL", "GOOGL", "MSFT", "AMZN", "TSLA", "META", "NVDA", "AMD",
            "NFLX", "BABA", "ORCL", "CRM", "ADBE", "INTC", "QCOM", "AVGO"
        ]
        
        # Apply search filter
        if search:
            mock_symbols = [s for s in mock_symbols if search.upper() in s]
        
        # Apply pagination
        start_idx = offset
        end_idx = offset + limit
        
        return mock_symbols[start_idx:end_idx]
        
    except Exception as e:
        logger.error(f"Error getting available symbols: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/bar-sizes", response_model=List[str])
async def get_supported_bar_sizes() -> List[str]:
    """
    Get list of supported bar sizes.
    
    Returns all bar sizes supported by the historical data service.
    """
    return [size.value for size in BarSize]


@router.get("/data-types", response_model=List[str])
async def get_supported_data_types() -> List[str]:
    """
    Get list of supported data types.
    
    Returns all data types supported by the historical data service.
    """
    return [dtype.value for dtype in DataType]