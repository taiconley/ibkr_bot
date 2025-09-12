"""
Common Pydantic models for the IBKR Trading Platform API.

This module contains shared models used across multiple endpoints
for request validation and response serialization.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any, Union
from pydantic import BaseModel, Field, validator, EmailStr
from enum import Enum


class ResponseStatus(str, Enum):
    """Response status enumeration."""
    SUCCESS = "success"
    ERROR = "error"
    WARNING = "warning"


class BaseResponse(BaseModel):
    """Base response model."""
    status: ResponseStatus = ResponseStatus.SUCCESS
    message: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    correlation_id: Optional[str] = None


class ErrorResponse(BaseResponse):
    """Error response model."""
    status: ResponseStatus = ResponseStatus.ERROR
    error_code: Optional[str] = None
    error_details: Optional[Dict[str, Any]] = None


class PaginationRequest(BaseModel):
    """Pagination request model."""
    skip: int = Field(default=0, ge=0, description="Number of items to skip")
    limit: int = Field(default=100, ge=1, le=1000, description="Maximum number of items to return")


class PaginationResponse(BaseModel):
    """Pagination response model."""
    total: int = Field(description="Total number of items")
    skip: int = Field(description="Number of items skipped")
    limit: int = Field(description="Maximum number of items returned")
    has_next: bool = Field(description="Whether there are more items")


class PaginatedResponse(BaseResponse):
    """Paginated response model."""
    data: List[Any] = Field(description="List of items")
    pagination: PaginationResponse = Field(description="Pagination information")


class HealthCheckResponse(BaseModel):
    """Health check response model."""
    status: str = Field(description="Overall health status")
    services: Dict[str, Union[bool, str]] = Field(description="Individual service health")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    uptime_seconds: Optional[float] = None


class ValidationError(BaseModel):
    """Validation error model."""
    field: str = Field(description="Field that failed validation")
    message: str = Field(description="Validation error message")
    value: Any = Field(description="Invalid value")


class BulkOperationRequest(BaseModel):
    """Bulk operation request model."""
    operation: str = Field(description="Operation to perform")
    items: List[Dict[str, Any]] = Field(description="Items to process")
    options: Optional[Dict[str, Any]] = Field(default=None, description="Additional options")


class BulkOperationResponse(BaseResponse):
    """Bulk operation response model."""
    total_items: int = Field(description="Total number of items processed")
    successful_items: int = Field(description="Number of successfully processed items")
    failed_items: int = Field(description="Number of failed items")
    errors: Optional[List[Dict[str, Any]]] = Field(default=None, description="List of errors")


class DateRangeRequest(BaseModel):
    """Date range request model."""
    start_date: datetime = Field(description="Start date (inclusive)")
    end_date: datetime = Field(description="End date (inclusive)")
    
    @validator('end_date')
    def end_date_must_be_after_start_date(cls, v, values):
        """Validate that end_date is after start_date."""
        if 'start_date' in values and v <= values['start_date']:
            raise ValueError('end_date must be after start_date')
        return v


class TimeFrame(str, Enum):
    """Time frame enumeration."""
    MINUTE_1 = "1 min"
    MINUTE_5 = "5 mins"
    MINUTE_15 = "15 mins"
    MINUTE_30 = "30 mins"
    HOUR_1 = "1 hour"
    HOUR_4 = "4 hours"
    DAY_1 = "1 day"
    WEEK_1 = "1 week"
    MONTH_1 = "1 month"


class Symbol(BaseModel):
    """Symbol model."""
    symbol: str = Field(min_length=1, max_length=20, description="Symbol ticker")
    exchange: Optional[str] = Field(default=None, max_length=10, description="Exchange code")
    currency: Optional[str] = Field(default="USD", max_length=3, description="Currency code")
    security_type: Optional[str] = Field(default="STK", max_length=10, description="Security type")
    
    @validator('symbol')
    def symbol_must_be_uppercase(cls, v):
        """Convert symbol to uppercase."""
        return v.upper() if v else v
    
    @validator('currency')
    def currency_must_be_uppercase(cls, v):
        """Convert currency to uppercase."""
        return v.upper() if v else v


class SymbolResponse(BaseResponse):
    """Symbol response model."""
    symbol_id: int = Field(description="Unique symbol ID")
    symbol: str = Field(description="Symbol ticker")
    exchange: Optional[str] = Field(description="Exchange code")
    currency: str = Field(description="Currency code")
    security_type: str = Field(description="Security type")
    name: Optional[str] = Field(description="Security name")
    is_active: bool = Field(description="Whether symbol is active")
    created_at: datetime = Field(description="Creation timestamp")
    updated_at: Optional[datetime] = Field(description="Last update timestamp")


class ConfigurationItem(BaseModel):
    """Configuration item model."""
    key: str = Field(min_length=1, max_length=100, description="Configuration key")
    value: Any = Field(description="Configuration value")
    description: Optional[str] = Field(max_length=500, description="Configuration description")
    is_secret: bool = Field(default=False, description="Whether value is sensitive")


class SystemMetrics(BaseModel):
    """System metrics model."""
    cpu_usage: float = Field(ge=0, le=100, description="CPU usage percentage")
    memory_usage: float = Field(ge=0, le=100, description="Memory usage percentage")
    disk_usage: float = Field(ge=0, le=100, description="Disk usage percentage")
    active_connections: int = Field(ge=0, description="Number of active connections")
    requests_per_minute: float = Field(ge=0, description="Requests per minute")
    error_rate: float = Field(ge=0, le=100, description="Error rate percentage")
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class LogLevel(str, Enum):
    """Log level enumeration."""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class LogEntry(BaseModel):
    """Log entry model."""
    timestamp: datetime = Field(description="Log timestamp")
    level: LogLevel = Field(description="Log level")
    logger: str = Field(description="Logger name")
    message: str = Field(description="Log message")
    correlation_id: Optional[str] = Field(description="Request correlation ID")
    extra: Optional[Dict[str, Any]] = Field(description="Additional log data")


class TaskStatus(str, Enum):
    """Task status enumeration."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskResponse(BaseResponse):
    """Async task response model."""
    task_id: str = Field(description="Unique task ID")
    status: TaskStatus = Field(description="Task status")
    progress: Optional[float] = Field(ge=0, le=100, description="Task progress percentage")
    result: Optional[Any] = Field(description="Task result (if completed)")
    error: Optional[str] = Field(description="Error message (if failed)")
    created_at: datetime = Field(description="Task creation timestamp")
    started_at: Optional[datetime] = Field(description="Task start timestamp")
    completed_at: Optional[datetime] = Field(description="Task completion timestamp")


class FileUploadResponse(BaseResponse):
    """File upload response model."""
    filename: str = Field(description="Uploaded filename")
    file_size: int = Field(description="File size in bytes")
    content_type: str = Field(description="File content type")
    upload_id: str = Field(description="Unique upload ID")
    file_path: str = Field(description="Server file path")


class ExportRequest(BaseModel):
    """Export request model."""
    format: str = Field(description="Export format (csv, json, excel)")
    filters: Optional[Dict[str, Any]] = Field(description="Data filters")
    columns: Optional[List[str]] = Field(description="Columns to include")
    date_range: Optional[DateRangeRequest] = Field(description="Date range filter")
    
    @validator('format')
    def format_must_be_valid(cls, v):
        """Validate export format."""
        valid_formats = ['csv', 'json', 'excel', 'parquet']
        if v.lower() not in valid_formats:
            raise ValueError(f'format must be one of: {", ".join(valid_formats)}')
        return v.lower()


class ImportRequest(BaseModel):
    """Import request model."""
    file_path: str = Field(description="Path to file to import")
    format: str = Field(description="File format")
    options: Optional[Dict[str, Any]] = Field(description="Import options")
    validate_only: bool = Field(default=False, description="Only validate, don't import")


class WebSocketMessage(BaseModel):
    """WebSocket message model."""
    type: str = Field(description="Message type")
    data: Any = Field(description="Message data")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    correlation_id: Optional[str] = Field(description="Message correlation ID")


class SubscriptionRequest(BaseModel):
    """Subscription request model."""
    channel: str = Field(description="Channel to subscribe to")
    filters: Optional[Dict[str, Any]] = Field(description="Subscription filters")
    options: Optional[Dict[str, Any]] = Field(description="Subscription options")


class SubscriptionResponse(BaseResponse):
    """Subscription response model."""
    subscription_id: str = Field(description="Unique subscription ID")
    channel: str = Field(description="Subscribed channel")
    status: str = Field(description="Subscription status")
    expires_at: Optional[datetime] = Field(description="Subscription expiration")
