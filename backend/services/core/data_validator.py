"""
Data Validation Service for the IBKR Trading Platform.

This module provides comprehensive data validation, normalization,
and quality checks for market data received from IBKR.
"""

from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Tuple
from decimal import Decimal, InvalidOperation
from dataclasses import dataclass
from enum import Enum
import logging
import re

from api.v1.models.data_models import HistoricalBar

logger = logging.getLogger(__name__)


class ValidationSeverity(str, Enum):
    """Validation issue severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class ValidationCategory(str, Enum):
    """Validation issue categories."""
    PRICE = "price"
    VOLUME = "volume"
    TIMESTAMP = "timestamp"
    OHLC = "ohlc"
    SYMBOL = "symbol"
    RANGE = "range"
    COMPLETENESS = "completeness"


@dataclass
class ValidationIssue:
    """Represents a data validation issue."""
    category: ValidationCategory
    severity: ValidationSeverity
    message: str
    field: Optional[str] = None
    value: Optional[Any] = None
    expected: Optional[Any] = None
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


@dataclass
class ValidationResult:
    """Result of data validation."""
    is_valid: bool
    issues: List[ValidationIssue]
    corrected_data: Optional[Any] = None
    stats: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.stats is None:
            self.stats = {
                'total_issues': len(self.issues),
                'critical_issues': len([i for i in self.issues if i.severity == ValidationSeverity.CRITICAL]),
                'error_issues': len([i for i in self.issues if i.severity == ValidationSeverity.ERROR]),
                'warning_issues': len([i for i in self.issues if i.severity == ValidationSeverity.WARNING]),
                'info_issues': len([i for i in self.issues if i.severity == ValidationSeverity.INFO])
            }


class DataValidator:
    """
    Comprehensive data validator for IBKR market data.
    
    Provides validation, normalization, and quality checks for:
    - Historical bars (OHLCV data)
    - Real-time quotes
    - Account information
    - Position data
    """
    
    def __init__(self):
        # Price validation limits
        self.min_price = Decimal('0.01')  # Minimum valid price
        self.max_price = Decimal('100000.00')  # Maximum reasonable price
        self.max_price_change = Decimal('0.50')  # 50% max price change
        
        # Volume validation limits
        self.min_volume = 0
        self.max_volume = 1_000_000_000  # 1 billion shares
        
        # Symbol validation
        self.valid_symbol_pattern = re.compile(r'^[A-Z]{1,5}$')  # 1-5 uppercase letters
        
        # Statistics
        self.stats = {
            'total_validations': 0,
            'failed_validations': 0,
            'corrected_items': 0,
            'issues_by_category': {},
            'issues_by_severity': {},
            'last_validation': None
        }
    
    def validate_historical_bar(
        self,
        bar: HistoricalBar,
        previous_bar: Optional[HistoricalBar] = None,
        auto_correct: bool = True
    ) -> ValidationResult:
        """
        Validate a historical bar.
        
        Args:
            bar: Historical bar to validate
            previous_bar: Previous bar for comparison (optional)
            auto_correct: Whether to auto-correct minor issues
            
        Returns:
            Validation result
        """
        self.stats['total_validations'] += 1
        issues = []
        corrected_bar = bar.copy() if auto_correct else None
        
        try:
            # Validate timestamp
            timestamp_issues = self._validate_timestamp(bar.timestamp)
            issues.extend(timestamp_issues)
            
            # Validate symbol (if available)
            if hasattr(bar, 'symbol') and bar.symbol:
                symbol_issues = self._validate_symbol(bar.symbol)
                issues.extend(symbol_issues)
            
            # Validate prices
            price_issues = self._validate_prices(bar, corrected_bar, auto_correct)
            issues.extend(price_issues)
            
            # Validate OHLC relationships
            ohlc_issues = self._validate_ohlc_relationships(bar, corrected_bar, auto_correct)
            issues.extend(ohlc_issues)
            
            # Validate volume
            volume_issues = self._validate_volume(bar.volume, corrected_bar, auto_correct)
            issues.extend(volume_issues)
            
            # Validate against previous bar if provided
            if previous_bar:
                comparison_issues = self._validate_bar_sequence(bar, previous_bar, corrected_bar, auto_correct)
                issues.extend(comparison_issues)
            
            # Update statistics
            self._update_stats(issues)
            
            # Determine if validation passed
            critical_errors = [i for i in issues if i.severity in [ValidationSeverity.CRITICAL, ValidationSeverity.ERROR]]
            is_valid = len(critical_errors) == 0
            
            if not is_valid:
                self.stats['failed_validations'] += 1
            
            if corrected_bar and corrected_bar != bar:
                self.stats['corrected_items'] += 1
            
            return ValidationResult(
                is_valid=is_valid,
                issues=issues,
                corrected_data=corrected_bar if corrected_bar != bar else None
            )
            
        except Exception as e:
            logger.error(f"Error validating historical bar: {e}")
            issues.append(ValidationIssue(
                category=ValidationCategory.COMPLETENESS,
                severity=ValidationSeverity.CRITICAL,
                message=f"Validation failed: {e}"
            ))
            
            return ValidationResult(is_valid=False, issues=issues)
    
    def validate_historical_bars(
        self,
        bars: List[HistoricalBar],
        auto_correct: bool = True
    ) -> ValidationResult:
        """
        Validate a list of historical bars.
        
        Args:
            bars: List of historical bars
            auto_correct: Whether to auto-correct minor issues
            
        Returns:
            Validation result for the entire dataset
        """
        if not bars:
            return ValidationResult(
                is_valid=False,
                issues=[ValidationIssue(
                    category=ValidationCategory.COMPLETENESS,
                    severity=ValidationSeverity.ERROR,
                    message="No bars provided for validation"
                )]
            )
        
        all_issues = []
        corrected_bars = []
        valid_count = 0
        
        # Sort bars by timestamp
        sorted_bars = sorted(bars, key=lambda x: x.timestamp)
        
        for i, bar in enumerate(sorted_bars):
            previous_bar = sorted_bars[i-1] if i > 0 else None
            
            result = self.validate_historical_bar(bar, previous_bar, auto_correct)
            all_issues.extend(result.issues)
            
            if result.is_valid:
                valid_count += 1
            
            # Use corrected data if available
            corrected_bars.append(result.corrected_data or bar)
        
        # Check for gaps in data
        gap_issues = self._validate_data_completeness(sorted_bars)
        all_issues.extend(gap_issues)
        
        # Overall validation result
        critical_errors = [i for i in all_issues if i.severity in [ValidationSeverity.CRITICAL, ValidationSeverity.ERROR]]
        is_valid = len(critical_errors) == 0 and valid_count == len(bars)
        
        return ValidationResult(
            is_valid=is_valid,
            issues=all_issues,
            corrected_data=corrected_bars if auto_correct else None,
            stats={
                'total_bars': len(bars),
                'valid_bars': valid_count,
                'corrected_bars': len([b for b in corrected_bars if b != bars[corrected_bars.index(b)]]),
                'validation_rate': valid_count / len(bars) if bars else 0
            }
        )
    
    def validate_quote_data(
        self,
        quote_data: Dict[str, Any],
        auto_correct: bool = True
    ) -> ValidationResult:
        """
        Validate real-time quote data.
        
        Args:
            quote_data: Quote data dictionary
            auto_correct: Whether to auto-correct minor issues
            
        Returns:
            Validation result
        """
        issues = []
        corrected_data = quote_data.copy() if auto_correct else None
        
        try:
            # Validate required fields
            required_fields = ['symbol']
            for field in required_fields:
                if field not in quote_data or quote_data[field] is None:
                    issues.append(ValidationIssue(
                        category=ValidationCategory.COMPLETENESS,
                        severity=ValidationSeverity.ERROR,
                        message=f"Missing required field: {field}",
                        field=field
                    ))
            
            # Validate symbol
            if 'symbol' in quote_data:
                symbol_issues = self._validate_symbol(quote_data['symbol'])
                issues.extend(symbol_issues)
            
            # Validate prices
            price_fields = ['bid', 'ask', 'last']
            for field in price_fields:
                if field in quote_data and quote_data[field] is not None:
                    price_issues = self._validate_price_value(quote_data[field], field)
                    issues.extend(price_issues)
                    
                    if auto_correct and corrected_data:
                        corrected_price = self._correct_price_value(quote_data[field])
                        if corrected_price != quote_data[field]:
                            corrected_data[field] = corrected_price
            
            # Validate bid-ask spread
            if 'bid' in quote_data and 'ask' in quote_data:
                if quote_data['bid'] and quote_data['ask']:
                    spread_issues = self._validate_bid_ask_spread(quote_data['bid'], quote_data['ask'])
                    issues.extend(spread_issues)
            
            # Validate sizes
            size_fields = ['bid_size', 'ask_size', 'last_size', 'volume']
            for field in size_fields:
                if field in quote_data and quote_data[field] is not None:
                    size_issues = self._validate_size_value(quote_data[field], field)
                    issues.extend(size_issues)
            
            is_valid = len([i for i in issues if i.severity in [ValidationSeverity.CRITICAL, ValidationSeverity.ERROR]]) == 0
            
            return ValidationResult(
                is_valid=is_valid,
                issues=issues,
                corrected_data=corrected_data if corrected_data != quote_data else None
            )
            
        except Exception as e:
            logger.error(f"Error validating quote data: {e}")
            return ValidationResult(
                is_valid=False,
                issues=[ValidationIssue(
                    category=ValidationCategory.COMPLETENESS,
                    severity=ValidationSeverity.CRITICAL,
                    message=f"Quote validation failed: {e}"
                )]
            )
    
    def get_validation_stats(self) -> Dict[str, Any]:
        """Get validation statistics."""
        return {
            **self.stats,
            'validation_rate': (
                (self.stats['total_validations'] - self.stats['failed_validations']) / 
                max(self.stats['total_validations'], 1)
            ),
            'correction_rate': (
                self.stats['corrected_items'] / 
                max(self.stats['total_validations'], 1)
            )
        }
    
    def reset_stats(self):
        """Reset validation statistics."""
        self.stats = {
            'total_validations': 0,
            'failed_validations': 0,
            'corrected_items': 0,
            'issues_by_category': {},
            'issues_by_severity': {},
            'last_validation': None
        }
    
    # Private validation methods
    
    def _validate_timestamp(self, timestamp: datetime) -> List[ValidationIssue]:
        """Validate timestamp."""
        issues = []
        
        if not timestamp:
            issues.append(ValidationIssue(
                category=ValidationCategory.TIMESTAMP,
                severity=ValidationSeverity.ERROR,
                message="Timestamp is missing",
                field="timestamp"
            ))
            return issues
        
        # Use timezone-aware datetime for comparison
        from datetime import timezone
        if timestamp.tzinfo is not None:
            now = datetime.now(timezone.utc)
        else:
            now = datetime.now()
        
        # Check if timestamp is too far in the future
        if timestamp > now + timedelta(hours=1):
            issues.append(ValidationIssue(
                category=ValidationCategory.TIMESTAMP,
                severity=ValidationSeverity.WARNING,
                message=f"Timestamp is in the future: {timestamp}",
                field="timestamp",
                value=timestamp
            ))
        
        # Check if timestamp is too old (more than 10 years)
        if timestamp < now - timedelta(days=3650):
            issues.append(ValidationIssue(
                category=ValidationCategory.TIMESTAMP,
                severity=ValidationSeverity.WARNING,
                message=f"Timestamp is very old: {timestamp}",
                field="timestamp",
                value=timestamp
            ))
        
        return issues
    
    def _validate_symbol(self, symbol: str) -> List[ValidationIssue]:
        """Validate symbol format."""
        issues = []
        
        if not symbol:
            issues.append(ValidationIssue(
                category=ValidationCategory.SYMBOL,
                severity=ValidationSeverity.ERROR,
                message="Symbol is empty",
                field="symbol"
            ))
            return issues
        
        if not self.valid_symbol_pattern.match(symbol):
            issues.append(ValidationIssue(
                category=ValidationCategory.SYMBOL,
                severity=ValidationSeverity.WARNING,
                message=f"Symbol format may be invalid: {symbol}",
                field="symbol",
                value=symbol
            ))
        
        return issues
    
    def _validate_prices(
        self,
        bar: HistoricalBar,
        corrected_bar: Optional[HistoricalBar],
        auto_correct: bool
    ) -> List[ValidationIssue]:
        """Validate price values."""
        issues = []
        
        price_fields = ['open_price', 'high_price', 'low_price', 'close_price']
        
        for field in price_fields:
            price_str = getattr(bar, field)
            if price_str:
                try:
                    price = Decimal(price_str)
                    price_issues = self._validate_price_value(price, field)
                    issues.extend(price_issues)
                    
                    # Auto-correct if needed
                    if auto_correct and corrected_bar:
                        corrected_price = self._correct_price_value(price)
                        if corrected_price != price:
                            setattr(corrected_bar, field, str(corrected_price))
                            
                except (InvalidOperation, ValueError):
                    issues.append(ValidationIssue(
                        category=ValidationCategory.PRICE,
                        severity=ValidationSeverity.ERROR,
                        message=f"Invalid price format: {price_str}",
                        field=field,
                        value=price_str
                    ))
        
        return issues
    
    def _validate_price_value(self, price: Decimal, field: str) -> List[ValidationIssue]:
        """Validate a single price value."""
        issues = []
        
        if price <= 0:
            issues.append(ValidationIssue(
                category=ValidationCategory.PRICE,
                severity=ValidationSeverity.ERROR,
                message=f"Price must be positive: {price}",
                field=field,
                value=price
            ))
        
        if price < self.min_price:
            issues.append(ValidationIssue(
                category=ValidationCategory.PRICE,
                severity=ValidationSeverity.WARNING,
                message=f"Price is very low: {price}",
                field=field,
                value=price
            ))
        
        if price > self.max_price:
            issues.append(ValidationIssue(
                category=ValidationCategory.PRICE,
                severity=ValidationSeverity.WARNING,
                message=f"Price is very high: {price}",
                field=field,
                value=price
            ))
        
        return issues
    
    def _validate_ohlc_relationships(
        self,
        bar: HistoricalBar,
        corrected_bar: Optional[HistoricalBar],
        auto_correct: bool
    ) -> List[ValidationIssue]:
        """Validate OHLC price relationships."""
        issues = []
        
        try:
            open_price = Decimal(bar.open_price) if bar.open_price else None
            high_price = Decimal(bar.high_price) if bar.high_price else None
            low_price = Decimal(bar.low_price) if bar.low_price else None
            close_price = Decimal(bar.close_price) if bar.close_price else None
            
            prices = [p for p in [open_price, high_price, low_price, close_price] if p is not None]
            
            if len(prices) < 4:
                issues.append(ValidationIssue(
                    category=ValidationCategory.OHLC,
                    severity=ValidationSeverity.WARNING,
                    message="Missing OHLC price data"
                ))
                return issues
            
            # High should be the highest price
            if high_price < max(open_price, close_price):
                issues.append(ValidationIssue(
                    category=ValidationCategory.OHLC,
                    severity=ValidationSeverity.ERROR,
                    message=f"High price ({high_price}) is less than open/close",
                    field="high_price",
                    value=high_price
                ))
                
                if auto_correct and corrected_bar:
                    corrected_high = max(open_price, close_price, high_price)
                    corrected_bar.high_price = str(corrected_high)
            
            # Low should be the lowest price
            if low_price > min(open_price, close_price):
                issues.append(ValidationIssue(
                    category=ValidationCategory.OHLC,
                    severity=ValidationSeverity.ERROR,
                    message=f"Low price ({low_price}) is greater than open/close",
                    field="low_price",
                    value=low_price
                ))
                
                if auto_correct and corrected_bar:
                    corrected_low = min(open_price, close_price, low_price)
                    corrected_bar.low_price = str(corrected_low)
            
            # High should be >= Low
            if high_price < low_price:
                issues.append(ValidationIssue(
                    category=ValidationCategory.OHLC,
                    severity=ValidationSeverity.CRITICAL,
                    message=f"High price ({high_price}) is less than low price ({low_price})",
                    field="ohlc"
                ))
                
                if auto_correct and corrected_bar:
                    # Swap high and low
                    corrected_bar.high_price = str(low_price)
                    corrected_bar.low_price = str(high_price)
            
        except (InvalidOperation, ValueError) as e:
            issues.append(ValidationIssue(
                category=ValidationCategory.OHLC,
                severity=ValidationSeverity.ERROR,
                message=f"Error validating OHLC relationships: {e}"
            ))
        
        return issues
    
    def _validate_volume(
        self,
        volume: Optional[int],
        corrected_bar: Optional[HistoricalBar],
        auto_correct: bool
    ) -> List[ValidationIssue]:
        """Validate volume data."""
        issues = []
        
        if volume is None:
            issues.append(ValidationIssue(
                category=ValidationCategory.VOLUME,
                severity=ValidationSeverity.INFO,
                message="Volume data is missing",
                field="volume"
            ))
            return issues
        
        if volume < self.min_volume:
            issues.append(ValidationIssue(
                category=ValidationCategory.VOLUME,
                severity=ValidationSeverity.WARNING,
                message=f"Volume is negative or zero: {volume}",
                field="volume",
                value=volume
            ))
            
            if auto_correct and corrected_bar:
                corrected_bar.volume = 0
        
        if volume > self.max_volume:
            issues.append(ValidationIssue(
                category=ValidationCategory.VOLUME,
                severity=ValidationSeverity.WARNING,
                message=f"Volume is extremely high: {volume}",
                field="volume",
                value=volume
            ))
        
        return issues
    
    def _validate_bar_sequence(
        self,
        current_bar: HistoricalBar,
        previous_bar: HistoricalBar,
        corrected_bar: Optional[HistoricalBar],
        auto_correct: bool
    ) -> List[ValidationIssue]:
        """Validate bar sequence consistency."""
        issues = []
        
        # Check timestamp order
        if current_bar.timestamp <= previous_bar.timestamp:
            issues.append(ValidationIssue(
                category=ValidationCategory.TIMESTAMP,
                severity=ValidationSeverity.ERROR,
                message=f"Bar timestamp ({current_bar.timestamp}) is not after previous bar ({previous_bar.timestamp})",
                field="timestamp"
            ))
        
        # Check for extreme price changes
        try:
            current_close = Decimal(current_bar.close_price) if current_bar.close_price else None
            previous_close = Decimal(previous_bar.close_price) if previous_bar.close_price else None
            
            if current_close and previous_close and previous_close > 0:
                price_change = abs((current_close - previous_close) / previous_close)
                
                if price_change > self.max_price_change:
                    issues.append(ValidationIssue(
                        category=ValidationCategory.PRICE,
                        severity=ValidationSeverity.WARNING,
                        message=f"Large price change: {price_change:.2%} from previous bar",
                        field="close_price",
                        value=current_close
                    ))
                    
        except (InvalidOperation, ValueError, ZeroDivisionError):
            pass  # Skip price change validation if data is invalid
        
        return issues
    
    def _validate_data_completeness(self, bars: List[HistoricalBar]) -> List[ValidationIssue]:
        """Validate data completeness (check for gaps)."""
        issues = []
        
        if len(bars) < 2:
            return issues
        
        # Check for time gaps (this is a simple check - could be more sophisticated)
        for i in range(1, len(bars)):
            current_bar = bars[i]
            previous_bar = bars[i-1]
            
            time_diff = current_bar.timestamp - previous_bar.timestamp
            
            # For daily bars, expect roughly 1 day (allowing for weekends)
            if time_diff > timedelta(days=7):
                issues.append(ValidationIssue(
                    category=ValidationCategory.COMPLETENESS,
                    severity=ValidationSeverity.INFO,
                    message=f"Large time gap detected: {time_diff} between bars",
                    field="timestamp"
                ))
        
        return issues
    
    def _validate_bid_ask_spread(self, bid: float, ask: float) -> List[ValidationIssue]:
        """Validate bid-ask spread."""
        issues = []
        
        if ask <= bid:
            issues.append(ValidationIssue(
                category=ValidationCategory.PRICE,
                severity=ValidationSeverity.ERROR,
                message=f"Ask price ({ask}) must be greater than bid price ({bid})",
                field="spread"
            ))
        
        # Check for unreasonably wide spread (more than 10%)
        if bid > 0:
            spread_pct = (ask - bid) / bid
            if spread_pct > 0.1:  # 10%
                issues.append(ValidationIssue(
                    category=ValidationCategory.PRICE,
                    severity=ValidationSeverity.WARNING,
                    message=f"Wide bid-ask spread: {spread_pct:.2%}",
                    field="spread"
                ))
        
        return issues
    
    def _validate_size_value(self, size: int, field: str) -> List[ValidationIssue]:
        """Validate size/volume values."""
        issues = []
        
        if size < 0:
            issues.append(ValidationIssue(
                category=ValidationCategory.VOLUME,
                severity=ValidationSeverity.ERROR,
                message=f"Size cannot be negative: {size}",
                field=field,
                value=size
            ))
        
        return issues
    
    def _correct_price_value(self, price: Decimal) -> Decimal:
        """Auto-correct price value."""
        if price <= 0:
            return self.min_price
        
        if price > self.max_price:
            return self.max_price
        
        return price
    
    def _update_stats(self, issues: List[ValidationIssue]):
        """Update validation statistics."""
        self.stats['last_validation'] = datetime.now()
        
        for issue in issues:
            # Count by category
            category = issue.category.value
            self.stats['issues_by_category'][category] = self.stats['issues_by_category'].get(category, 0) + 1
            
            # Count by severity
            severity = issue.severity.value
            self.stats['issues_by_severity'][severity] = self.stats['issues_by_severity'].get(severity, 0) + 1


# Global data validator instance
data_validator = DataValidator()
