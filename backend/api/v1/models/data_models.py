"""
Pydantic models for data services API requests and responses.

This module defines all data structures used for historical and live market data
endpoints, including validation rules and serialization formats.
"""

from datetime import datetime
from typing import List, Optional, Dict, Any, Union
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field, validator, model_validator
from pydantic.types import constr, conint


class BarSize(str, Enum):
    """Supported bar sizes for historical data."""
    SEC_1 = "1 sec"
    SEC_5 = "5 secs"
    SEC_10 = "10 secs"
    SEC_15 = "15 secs"
    SEC_30 = "30 secs"
    MIN_1 = "1 min"
    MIN_2 = "2 mins"
    MIN_3 = "3 mins"
    MIN_5 = "5 mins"
    MIN_10 = "10 mins"
    MIN_15 = "15 mins"
    MIN_20 = "20 mins"
    MIN_30 = "30 mins"
    HOUR_1 = "1 hour"
    HOUR_2 = "2 hours"
    HOUR_3 = "3 hours"
    HOUR_4 = "4 hours"
    HOUR_8 = "8 hours"
    DAY_1 = "1 day"
    WEEK_1 = "1 week"
    MONTH_1 = "1 month"


class DataType(str, Enum):
    """Supported data types for historical data."""
    TRADES = "TRADES"
    MIDPOINT = "MIDPOINT"
    BID = "BID"
    ASK = "ASK"
    BID_ASK = "BID_ASK"
    ADJUSTED_LAST = "ADJUSTED_LAST"


class HistoricalBar(BaseModel):
    """A single historical price bar."""
    timestamp: datetime = Field(..., description="Bar timestamp")
    open_price: str = Field(..., description="Opening price", pattern=r'^\d+(\.\d+)?$')
    high_price: str = Field(..., description="High price", pattern=r'^\d+(\.\d+)?$')
    low_price: str = Field(..., description="Low price", pattern=r'^\d+(\.\d+)?$')
    close_price: str = Field(..., description="Closing price", pattern=r'^\d+(\.\d+)?$')
    volume: int = Field(..., ge=0, description="Volume traded")
    wap: Optional[str] = Field(None, description="Weighted average price", pattern=r'^\d+(\.\d+)?$')
    trade_count: Optional[int] = Field(None, ge=0, description="Number of trades")
    
    @validator('open_price', 'high_price', 'low_price', 'close_price', 'wap', pre=True)
    def validate_prices(cls, v):
        """Validate price fields are positive numbers."""
        if v is None:
            return v
        try:
            price = Decimal(str(v))
            if price <= 0:
                raise ValueError("Price must be positive")
            return str(price)
        except (ValueError, TypeError):
            raise ValueError("Invalid price format")
    
    @model_validator(mode='before')
    @classmethod
    def validate_price_relationships(cls, values):
        """Validate price relationships (high >= low, etc.)."""
        try:
            high = Decimal(values.get('high_price', '0'))
            low = Decimal(values.get('low_price', '0'))
            open_price = Decimal(values.get('open_price', '0'))
            close_price = Decimal(values.get('close_price', '0'))
            
            if high < low:
                raise ValueError("High price cannot be less than low price")
            
            if not (low <= open_price <= high):
                raise ValueError("Open price must be between low and high")
            
            if not (low <= close_price <= high):
                raise ValueError("Close price must be between low and high")
                
        except (ValueError, TypeError) as e:
            if "cannot be less than" in str(e) or "must be between" in str(e):
                raise e
            # Skip validation if prices can't be converted (let other validators handle it)
            pass
        
        return values
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            Decimal: lambda v: str(v)
        }


class HistoricalDataRequest(BaseModel):
    """Request model for historical data."""
    symbol: constr(min_length=1, max_length=10, pattern=r'^[A-Z0-9]+$') = Field(
        ..., description="Stock symbol (e.g., 'AAPL')"
    )
    start_date: datetime = Field(..., description="Start date for data retrieval")
    end_date: datetime = Field(..., description="End date for data retrieval")
    bar_size: BarSize = Field(BarSize.DAY_1, description="Bar size")
    data_type: DataType = Field(DataType.TRADES, description="Type of data to retrieve")
    use_cache: bool = Field(True, description="Whether to use cached data")
    force_refresh: bool = Field(False, description="Force refresh from source")
    
    @validator('start_date', 'end_date')
    def validate_and_fix_timezone(cls, v):
        """Ensure dates are timezone-aware and not in the future."""
        from datetime import timezone
        
        # Make timezone-aware if needed
        if v.tzinfo is None:
            v = v.replace(tzinfo=timezone.utc)
        
        # Validate not in future (using timezone-aware comparison)
        now = datetime.now(timezone.utc)
        if v > now:
            raise ValueError("Date cannot be in the future")
        return v
    
    @validator('end_date')
    def validate_date_range(cls, v, values):
        """Validate end date is after start date."""
        if 'start_date' in values:
            start_date = values['start_date']
            # Both dates should now be timezone-aware from the previous validator
            if v <= start_date:
                raise ValueError("End date must be after start date")
        return v
    
    @model_validator(mode='after')
    @classmethod
    def validate_date_range_size(cls, values):
        """Validate date range is reasonable."""
        # This runs after field validation, so dates are already datetime objects
        start_date = values.start_date
        end_date = values.end_date
        
        if start_date and end_date:
            days_diff = (end_date - start_date).days
            max_days = 3650  # 10 years
            
            if days_diff > max_days:
                raise ValueError(f"Date range too large. Maximum {max_days} days allowed")
        
        return values


class BulkHistoricalDataRequest(BaseModel):
    """Request model for bulk historical data retrieval."""
    symbols: List[constr(min_length=1, max_length=10, pattern=r'^[A-Z0-9]+$')] = Field(
        ..., min_items=1, max_items=50, description="List of stock symbols"
    )
    start_date: datetime = Field(..., description="Start date for data retrieval")
    end_date: datetime = Field(..., description="End date for data retrieval")
    bar_size: BarSize = Field(BarSize.DAY_1, description="Bar size")
    data_type: DataType = Field(DataType.TRADES, description="Type of data to retrieve")
    max_concurrent: conint(ge=1, le=20) = Field(5, description="Maximum concurrent requests")
    
    @validator('symbols')
    def validate_unique_symbols(cls, v):
        """Ensure symbols are unique."""
        if len(v) != len(set(v)):
            raise ValueError("Symbols must be unique")
        return v
    
    @validator('start_date', 'end_date')
    def validate_and_fix_timezone(cls, v):
        """Ensure dates are timezone-aware and not in the future."""
        from datetime import timezone
        
        # Make timezone-aware if needed
        if v.tzinfo is None:
            v = v.replace(tzinfo=timezone.utc)
        
        # Validate not in future (using timezone-aware comparison)
        now = datetime.now(timezone.utc)
        if v > now:
            raise ValueError("Date cannot be in the future")
        return v
    
    @validator('end_date')
    def validate_date_range(cls, v, values):
        """Validate end date is after start date."""
        from datetime import timezone
        
        if 'start_date' in values:
            start_date = values['start_date']
            
            # Ensure both dates are timezone-aware for comparison
            if v.tzinfo is None:
                v = v.replace(tzinfo=timezone.utc)
            if start_date.tzinfo is None:
                start_date = start_date.replace(tzinfo=timezone.utc)
                
            if v <= start_date:
                raise ValueError("End date must be after start date")
        return v


class HistoricalDataResponse(BaseModel):
    """Response model for historical data."""
    symbol: str = Field(..., description="Stock symbol")
    bars: List[HistoricalBar] = Field(..., description="Historical bars")
    bar_size: str = Field(..., description="Bar size used")
    data_type: str = Field(..., description="Data type used")
    start_date: datetime = Field(..., description="Actual start date of data")
    end_date: datetime = Field(..., description="Actual end date of data")
    total_bars: int = Field(..., ge=0, description="Total number of bars")
    from_cache: bool = Field(..., description="Whether data came from cache")
    data_gaps: List[Dict[str, datetime]] = Field(
        default_factory=list,
        description="List of detected data gaps"
    )
    
    @validator('total_bars')
    def validate_bar_count(cls, v, values):
        """Validate bar count matches actual bars."""
        if 'bars' in values and v != len(values['bars']):
            raise ValueError("Total bars count doesn't match actual bars")
        return v


class BulkHistoricalDataResponse(BaseModel):
    """Response model for bulk historical data retrieval."""
    data: Dict[str, HistoricalDataResponse] = Field(
        ..., description="Historical data by symbol"
    )
    successful_symbols: List[str] = Field(
        ..., description="Symbols that were successfully retrieved"
    )
    failed_symbols: List[str] = Field(
        ..., description="Symbols that failed to retrieve"
    )
    total_bars: int = Field(..., ge=0, description="Total bars across all symbols")
    processing_time_seconds: float = Field(
        ..., ge=0, description="Total processing time"
    )


class DataRangeInfo(BaseModel):
    """Information about available data range for a symbol."""
    symbol: str = Field(..., description="Stock symbol")
    bar_size: str = Field(..., description="Bar size")
    data_type: str = Field(..., description="Data type")
    start_date: Optional[datetime] = Field(None, description="Earliest available data")
    end_date: Optional[datetime] = Field(None, description="Latest available data")
    total_bars: int = Field(..., ge=0, description="Total bars available")
    data_gaps: List[Dict[str, datetime]] = Field(
        default_factory=list,
        description="Detected gaps in data"
    )
    last_updated: Optional[datetime] = Field(
        None, description="When data was last updated"
    )


class DataRangeRequest(BaseModel):
    """Request model for data range information."""
    symbol: constr(min_length=1, max_length=10, pattern=r'^[A-Z0-9]+$') = Field(
        ..., description="Stock symbol"
    )
    bar_size: BarSize = Field(BarSize.DAY_1, description="Bar size")
    data_type: DataType = Field(DataType.TRADES, description="Data type")


# Live Data Models

class Quote(BaseModel):
    """Real-time quote data (alias for QuoteData)."""
    symbol: str = Field(..., description="Stock symbol")
    bid: Optional[float] = Field(None, description="Bid price")
    ask: Optional[float] = Field(None, description="Ask price")
    last: Optional[float] = Field(None, description="Last trade price")
    bid_size: Optional[int] = Field(None, ge=0, description="Bid size")
    ask_size: Optional[int] = Field(None, ge=0, description="Ask size")
    last_size: Optional[int] = Field(None, ge=0, description="Last trade size")
    volume: Optional[int] = Field(None, ge=0, description="Total volume")
    timestamp: datetime = Field(..., description="Quote timestamp")


class RealTimeTick(BaseModel):
    """Real-time tick data."""
    symbol: str = Field(..., description="Stock symbol")
    tick_type: str = Field(..., description="Type of tick")
    price: Optional[float] = Field(None, description="Tick price")
    size: Optional[int] = Field(None, ge=0, description="Tick size")
    timestamp: datetime = Field(..., description="Tick timestamp")


class RealTimeBar(BaseModel):
    """Real-time bar data."""
    symbol: str = Field(..., description="Stock symbol")
    timestamp: datetime = Field(..., description="Bar timestamp")
    open_price: float = Field(..., description="Opening price")
    high_price: float = Field(..., description="High price")
    low_price: float = Field(..., description="Low price")
    close_price: float = Field(..., description="Closing price")
    volume: int = Field(..., ge=0, description="Volume")
    wap: Optional[float] = Field(None, description="Weighted average price")
    count: Optional[int] = Field(None, ge=0, description="Number of trades")


class QuoteData(BaseModel):
    """Real-time quote data."""
    symbol: str = Field(..., description="Stock symbol")
    bid_price: Optional[str] = Field(None, description="Bid price")
    ask_price: Optional[str] = Field(None, description="Ask price")
    bid_size: Optional[int] = Field(None, ge=0, description="Bid size")
    ask_size: Optional[int] = Field(None, ge=0, description="Ask size")
    last_price: Optional[str] = Field(None, description="Last trade price")
    last_size: Optional[int] = Field(None, ge=0, description="Last trade size")
    volume: Optional[int] = Field(None, ge=0, description="Total volume")
    timestamp: datetime = Field(..., description="Quote timestamp")
    
    @validator('bid_price', 'ask_price', 'last_price', pre=True)
    def validate_prices(cls, v):
        """Validate price fields."""
        if v is None:
            return v
        try:
            price = Decimal(str(v))
            if price <= 0:
                raise ValueError("Price must be positive")
            return str(price)
        except (ValueError, TypeError):
            raise ValueError("Invalid price format")


class SubscriptionRequest(BaseModel):
    """Request to subscribe to live data."""
    symbols: List[constr(min_length=1, max_length=10, pattern=r'^[A-Z0-9]+$')] = Field(
        ..., min_items=1, max_items=100, description="Symbols to subscribe to"
    )
    data_types: List[str] = Field(
        default_factory=lambda: ["quotes"],
        description="Types of data to subscribe to"
    )
    
    @validator('symbols')
    def validate_unique_symbols(cls, v):
        """Ensure symbols are unique."""
        if len(v) != len(set(v)):
            raise ValueError("Symbols must be unique")
        return v


class SubscriptionResponse(BaseModel):
    """Response for subscription request."""
    subscription_id: str = Field(..., description="Unique subscription ID")
    subscribed_symbols: List[str] = Field(
        ..., description="Successfully subscribed symbols"
    )
    failed_symbols: List[str] = Field(
        ..., description="Symbols that failed to subscribe"
    )
    websocket_url: str = Field(..., description="WebSocket URL for live data")


class LiveDataMessage(BaseModel):
    """WebSocket message for live data."""
    message_type: str = Field(..., description="Type of message")
    symbol: str = Field(..., description="Stock symbol")
    data: Union[QuoteData, Dict[str, Any]] = Field(..., description="Data payload")
    timestamp: datetime = Field(..., description="Message timestamp")


# Data Export/Import Models

class DataExportRequest(BaseModel):
    """Request for data export."""
    symbols: List[str] = Field(..., min_items=1, description="Symbols to export")
    start_date: datetime = Field(..., description="Start date")
    end_date: datetime = Field(..., description="End date")
    bar_size: BarSize = Field(BarSize.DAY_1, description="Bar size")
    format: str = Field("csv", description="Export format (csv, json, parquet)")
    include_metadata: bool = Field(True, description="Include metadata in export")
    
    @validator('format')
    def validate_format(cls, v):
        """Validate export format."""
        allowed_formats = ["csv", "json", "parquet"]
        if v.lower() not in allowed_formats:
            raise ValueError(f"Format must be one of: {', '.join(allowed_formats)}")
        return v.lower()


class DataExportResponse(BaseModel):
    """Response for data export."""
    export_id: str = Field(..., description="Unique export ID")
    download_url: str = Field(..., description="URL to download exported data")
    file_size_bytes: int = Field(..., ge=0, description="File size in bytes")
    record_count: int = Field(..., ge=0, description="Number of records exported")
    expires_at: datetime = Field(..., description="When download link expires")


class DataImportRequest(BaseModel):
    """Request for data import."""
    file_url: str = Field(..., description="URL of file to import")
    format: str = Field(..., description="File format")
    symbol_column: str = Field("symbol", description="Column name for symbol")
    timestamp_column: str = Field("timestamp", description="Column name for timestamp")
    validate_data: bool = Field(True, description="Whether to validate imported data")
    overwrite_existing: bool = Field(False, description="Overwrite existing data")


class DataImportResponse(BaseModel):
    """Response for data import."""
    import_id: str = Field(..., description="Unique import ID")
    status: str = Field(..., description="Import status")
    records_processed: int = Field(..., ge=0, description="Records processed")
    records_imported: int = Field(..., ge=0, description="Records successfully imported")
    records_skipped: int = Field(..., ge=0, description="Records skipped")
    errors: List[str] = Field(default_factory=list, description="Import errors")


# System Health Models for Data Services

class DataServiceHealth(BaseModel):
    """Health status for data services."""
    historical_data_service: bool = Field(..., description="Historical data service status")
    live_data_service: bool = Field(..., description="Live data service status")
    cache_service: bool = Field(..., description="Cache service status")
    database_connection: bool = Field(..., description="Database connection status")
    ibkr_connection: bool = Field(..., description="IBKR connection status")
    active_subscriptions: int = Field(..., ge=0, description="Number of active subscriptions")
    cache_hit_rate: float = Field(..., ge=0, le=1, description="Cache hit rate (0-1)")
    last_data_update: Optional[datetime] = Field(
        None, description="Last successful data update"
    )