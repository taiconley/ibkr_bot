"""
IBKR Error Handler for the IBKR Trading Platform.

This module provides comprehensive error handling, retry logic,
and circuit breaker functionality for IBKR API operations.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, Optional, Callable, Any, List
from dataclasses import dataclass, field
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ErrorSeverity(str, Enum):
    """Error severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class ErrorCategory(str, Enum):
    """Error categories."""
    CONNECTION = "connection"
    AUTHENTICATION = "authentication"
    PERMISSION = "permission"
    DATA = "data"
    ORDER = "order"
    RATE_LIMIT = "rate_limit"
    SYSTEM = "system"
    UNKNOWN = "unknown"


@dataclass
class IBKRError:
    """IBKR error information."""
    code: int
    message: str
    request_id: Optional[int] = None
    severity: ErrorSeverity = ErrorSeverity.ERROR
    category: ErrorCategory = ErrorCategory.UNKNOWN
    timestamp: datetime = field(default_factory=datetime.now)
    is_retryable: bool = False
    retry_delay: int = 1  # seconds
    max_retries: int = 3


@dataclass
class CircuitBreakerState:
    """Circuit breaker state."""
    failure_count: int = 0
    last_failure: Optional[datetime] = None
    state: str = "CLOSED"  # CLOSED, OPEN, HALF_OPEN
    failure_threshold: int = 5
    recovery_timeout: int = 60  # seconds


class IBKRErrorHandler:
    """
    Comprehensive error handler for IBKR API operations.
    
    Provides error classification, retry logic, circuit breaker,
    and error statistics tracking.
    """
    
    # IBKR Error Code Mappings
    ERROR_CODES = {
        # Connection Errors
        502: IBKRError(502, "Couldn't connect to TWS", severity=ErrorSeverity.CRITICAL, 
                      category=ErrorCategory.CONNECTION, is_retryable=True, retry_delay=5, max_retries=5),
        504: IBKRError(504, "Not connected", severity=ErrorSeverity.ERROR,
                      category=ErrorCategory.CONNECTION, is_retryable=True, retry_delay=2, max_retries=3),
        1100: IBKRError(1100, "Connectivity between IB and TWS has been lost", 
                       severity=ErrorSeverity.CRITICAL, category=ErrorCategory.CONNECTION, 
                       is_retryable=True, retry_delay=10, max_retries=3),
        1101: IBKRError(1101, "Connectivity between IB and TWS has been restored- data maintained",
                       severity=ErrorSeverity.INFO, category=ErrorCategory.CONNECTION, is_retryable=False),
        1102: IBKRError(1102, "Connectivity between IB and TWS has been restored- data lost",
                       severity=ErrorSeverity.WARNING, category=ErrorCategory.CONNECTION, is_retryable=False),
        
        # Authentication/Permission Errors
        200: IBKRError(200, "No security definition has been found for the request",
                      severity=ErrorSeverity.ERROR, category=ErrorCategory.DATA, is_retryable=False),
        201: IBKRError(201, "Order rejected - reason:", severity=ErrorSeverity.ERROR,
                      category=ErrorCategory.ORDER, is_retryable=False),
        202: IBKRError(202, "Order cancelled", severity=ErrorSeverity.INFO,
                      category=ErrorCategory.ORDER, is_retryable=False),
        203: IBKRError(203, "The security is not available or allowed for this account",
                      severity=ErrorSeverity.ERROR, category=ErrorCategory.PERMISSION, is_retryable=False),
        
        # Market Data Errors
        162: IBKRError(162, "Historical Market Data Service error message",
                      severity=ErrorSeverity.ERROR, category=ErrorCategory.DATA, 
                      is_retryable=True, retry_delay=5, max_retries=2),
        200: IBKRError(200, "No security definition has been found",
                      severity=ErrorSeverity.ERROR, category=ErrorCategory.DATA, is_retryable=False),
        321: IBKRError(321, "Error validating request", severity=ErrorSeverity.ERROR,
                      category=ErrorCategory.DATA, is_retryable=False),
        322: IBKRError(322, "Error processing request", severity=ErrorSeverity.ERROR,
                      category=ErrorCategory.DATA, is_retryable=True, retry_delay=2, max_retries=2),
        
        # Rate Limiting
        420: IBKRError(420, "Rate limit exceeded", severity=ErrorSeverity.WARNING,
                      category=ErrorCategory.RATE_LIMIT, is_retryable=True, retry_delay=30, max_retries=3),
        
        # System Errors
        2104: IBKRError(2104, "Market data farm connection is OK", severity=ErrorSeverity.INFO,
                       category=ErrorCategory.SYSTEM, is_retryable=False),
        2106: IBKRError(2106, "HMDS data farm connection is OK", severity=ErrorSeverity.INFO,
                       category=ErrorCategory.SYSTEM, is_retryable=False),
        2108: IBKRError(2108, "Market data farm connection is broken", severity=ErrorSeverity.ERROR,
                       category=ErrorCategory.SYSTEM, is_retryable=True, retry_delay=10, max_retries=3),
    }
    
    def __init__(self):
        self.circuit_breakers: Dict[str, CircuitBreakerState] = {}
        self.error_counts: Dict[int, int] = {}
        self.last_errors: Dict[int, datetime] = {}
        self.retry_counts: Dict[str, int] = {}
        
        # Statistics
        self.stats = {
            'total_errors': 0,
            'retryable_errors': 0,
            'non_retryable_errors': 0,
            'successful_retries': 0,
            'failed_retries': 0,
            'circuit_breaker_trips': 0,
            'last_error': None
        }
    
    def classify_error(self, error_code: int, error_message: str, request_id: Optional[int] = None) -> IBKRError:
        """
        Classify an IBKR error.
        
        Args:
            error_code: IBKR error code
            error_message: Error message
            request_id: Request ID (optional)
            
        Returns:
            Classified IBKRError object
        """
        # Get predefined error or create generic one
        if error_code in self.ERROR_CODES:
            error = self.ERROR_CODES[error_code]
            # Update with actual message and request_id
            error.message = error_message
            error.request_id = request_id
        else:
            # Create generic error for unknown codes
            error = IBKRError(
                code=error_code,
                message=error_message,
                request_id=request_id,
                severity=self._infer_severity(error_code, error_message),
                category=self._infer_category(error_code, error_message),
                is_retryable=self._infer_retryable(error_code, error_message)
            )
        
        # Update statistics
        self.stats['total_errors'] += 1
        self.error_counts[error_code] = self.error_counts.get(error_code, 0) + 1
        self.last_errors[error_code] = datetime.now()
        self.stats['last_error'] = {
            'code': error_code,
            'message': error_message,
            'timestamp': datetime.now().isoformat()
        }
        
        if error.is_retryable:
            self.stats['retryable_errors'] += 1
        else:
            self.stats['non_retryable_errors'] += 1
        
        logger.error(f"IBKR Error {error_code}: {error_message} (Severity: {error.severity}, "
                    f"Category: {error.category}, Retryable: {error.is_retryable})")
        
        return error
    
    async def handle_error_with_retry(
        self,
        operation: Callable,
        operation_name: str,
        error_code: int,
        error_message: str,
        request_id: Optional[int] = None,
        *args,
        **kwargs
    ) -> Any:
        """
        Handle error with automatic retry logic.
        
        Args:
            operation: Function to retry
            operation_name: Name of the operation for logging
            error_code: IBKR error code
            error_message: Error message
            request_id: Request ID
            *args, **kwargs: Arguments for the operation
            
        Returns:
            Result of successful operation
            
        Raises:
            Exception if all retries fail
        """
        error = self.classify_error(error_code, error_message, request_id)
        
        if not error.is_retryable:
            raise Exception(f"Non-retryable error {error_code}: {error_message}")
        
        # Check circuit breaker
        if self._is_circuit_breaker_open(operation_name):
            raise Exception(f"Circuit breaker open for {operation_name}")
        
        retry_key = f"{operation_name}_{request_id or 'global'}"
        current_retries = self.retry_counts.get(retry_key, 0)
        
        if current_retries >= error.max_retries:
            self._trip_circuit_breaker(operation_name)
            raise Exception(f"Max retries ({error.max_retries}) exceeded for {operation_name}")
        
        # Increment retry count
        self.retry_counts[retry_key] = current_retries + 1
        
        # Wait before retry
        delay = error.retry_delay * (2 ** current_retries)  # Exponential backoff
        logger.info(f"Retrying {operation_name} in {delay} seconds (attempt {current_retries + 1})")
        await asyncio.sleep(delay)
        
        try:
            result = await operation(*args, **kwargs)
            
            # Success - reset retry count and record success
            del self.retry_counts[retry_key]
            self.stats['successful_retries'] += 1
            self._reset_circuit_breaker(operation_name)
            
            return result
            
        except Exception as retry_error:
            logger.error(f"Retry {current_retries + 1} failed for {operation_name}: {retry_error}")
            self.stats['failed_retries'] += 1
            
            # If this was the last retry, trip circuit breaker
            if current_retries + 1 >= error.max_retries:
                self._trip_circuit_breaker(operation_name)
            
            raise retry_error
    
    def should_retry_error(self, error_code: int) -> bool:
        """Check if an error code should be retried."""
        if error_code in self.ERROR_CODES:
            return self.ERROR_CODES[error_code].is_retryable
        return self._infer_retryable(error_code, "")
    
    def get_retry_delay(self, error_code: int, attempt: int = 0) -> int:
        """Get retry delay for an error code with exponential backoff."""
        if error_code in self.ERROR_CODES:
            base_delay = self.ERROR_CODES[error_code].retry_delay
        else:
            base_delay = 1
        
        return base_delay * (2 ** attempt)
    
    def get_error_stats(self) -> Dict[str, Any]:
        """Get error handling statistics."""
        return {
            **self.stats,
            'error_counts': dict(self.error_counts),
            'active_retries': len(self.retry_counts),
            'circuit_breakers': {
                name: {
                    'state': cb.state,
                    'failure_count': cb.failure_count,
                    'last_failure': cb.last_failure.isoformat() if cb.last_failure else None
                }
                for name, cb in self.circuit_breakers.items()
            }
        }
    
    def reset_stats(self):
        """Reset error statistics."""
        self.error_counts.clear()
        self.last_errors.clear()
        self.retry_counts.clear()
        self.circuit_breakers.clear()
        
        self.stats = {
            'total_errors': 0,
            'retryable_errors': 0,
            'non_retryable_errors': 0,
            'successful_retries': 0,
            'failed_retries': 0,
            'circuit_breaker_trips': 0,
            'last_error': None
        }
    
    # Private methods
    
    def _infer_severity(self, error_code: int, error_message: str) -> ErrorSeverity:
        """Infer error severity from code and message."""
        if error_code >= 2000:
            return ErrorSeverity.INFO
        elif error_code >= 1000:
            return ErrorSeverity.WARNING
        elif error_code >= 500:
            return ErrorSeverity.CRITICAL
        else:
            return ErrorSeverity.ERROR
    
    def _infer_category(self, error_code: int, error_message: str) -> ErrorCategory:
        """Infer error category from code and message."""
        message_lower = error_message.lower()
        
        if "connect" in message_lower or "connection" in message_lower:
            return ErrorCategory.CONNECTION
        elif "permission" in message_lower or "not allowed" in message_lower:
            return ErrorCategory.PERMISSION
        elif "order" in message_lower:
            return ErrorCategory.ORDER
        elif "data" in message_lower or "market" in message_lower:
            return ErrorCategory.DATA
        elif "rate" in message_lower or "limit" in message_lower:
            return ErrorCategory.RATE_LIMIT
        else:
            return ErrorCategory.UNKNOWN
    
    def _infer_retryable(self, error_code: int, error_message: str) -> bool:
        """Infer if error is retryable from code and message."""
        # Connection errors are usually retryable
        if error_code in [502, 504, 1100, 2108]:
            return True
        
        # Rate limit errors are retryable
        if error_code == 420:
            return True
        
        # Some data errors are retryable
        if error_code in [162, 322]:
            return True
        
        # Most other errors are not retryable
        return False
    
    def _is_circuit_breaker_open(self, operation_name: str) -> bool:
        """Check if circuit breaker is open for an operation."""
        if operation_name not in self.circuit_breakers:
            return False
        
        cb = self.circuit_breakers[operation_name]
        
        if cb.state == "CLOSED":
            return False
        elif cb.state == "OPEN":
            # Check if recovery timeout has passed
            if (cb.last_failure and 
                (datetime.now() - cb.last_failure).total_seconds() > cb.recovery_timeout):
                cb.state = "HALF_OPEN"
                logger.info(f"Circuit breaker for {operation_name} moved to HALF_OPEN")
                return False
            return True
        elif cb.state == "HALF_OPEN":
            return False
        
        return False
    
    def _trip_circuit_breaker(self, operation_name: str):
        """Trip circuit breaker for an operation."""
        if operation_name not in self.circuit_breakers:
            self.circuit_breakers[operation_name] = CircuitBreakerState()
        
        cb = self.circuit_breakers[operation_name]
        cb.failure_count += 1
        cb.last_failure = datetime.now()
        
        if cb.failure_count >= cb.failure_threshold:
            cb.state = "OPEN"
            self.stats['circuit_breaker_trips'] += 1
            logger.error(f"Circuit breaker OPENED for {operation_name} after {cb.failure_count} failures")
    
    def _reset_circuit_breaker(self, operation_name: str):
        """Reset circuit breaker for an operation after success."""
        if operation_name in self.circuit_breakers:
            cb = self.circuit_breakers[operation_name]
            cb.failure_count = 0
            cb.state = "CLOSED"
            logger.info(f"Circuit breaker CLOSED for {operation_name}")


# Global error handler instance
ibkr_error_handler = IBKRErrorHandler()
