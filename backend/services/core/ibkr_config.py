"""
IBKR Configuration Manager for the IBKR Trading Platform.

This module provides configuration management, environment detection,
and connection validation for IBKR API operations.
"""

import os
import socket
from datetime import datetime, time
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class IBKREnvironment(str, Enum):
    """IBKR environment types."""
    PAPER = "paper"
    LIVE = "live"
    DEMO = "demo"


class ConnectionType(str, Enum):
    """IBKR connection types."""
    TWS = "tws"
    GATEWAY = "gateway"


@dataclass
class TradingHours:
    """Trading hours configuration."""
    market_open: time = time(9, 30)  # 9:30 AM
    market_close: time = time(16, 0)  # 4:00 PM
    pre_market_start: time = time(4, 0)  # 4:00 AM
    after_hours_end: time = time(20, 0)  # 8:00 PM
    timezone: str = "US/Eastern"


@dataclass
class RateLimits:
    """IBKR API rate limits."""
    historical_requests_per_second: int = 1
    market_data_subscriptions_max: int = 100
    order_requests_per_second: int = 50
    account_requests_per_minute: int = 50


@dataclass
class IBKRConnectionConfig:
    """Complete IBKR connection configuration."""
    # Connection settings
    host: str = "127.0.0.1"
    port: int = 7497
    client_id: int = 1
    environment: IBKREnvironment = IBKREnvironment.PAPER
    connection_type: ConnectionType = ConnectionType.TWS
    
    # Timeout settings
    connection_timeout: int = 30
    request_timeout: int = 60
    heartbeat_interval: int = 30
    
    # Retry settings
    auto_reconnect: bool = True
    max_reconnect_attempts: int = 5
    reconnect_delay: int = 5
    exponential_backoff: bool = True
    
    # Market data settings
    market_data_type: int = 4  # 1=live, 2=frozen, 3=delayed, 4=delayed-frozen
    use_rth_only: bool = True  # Regular trading hours only
    
    # Trading settings
    trading_hours: TradingHours = field(default_factory=TradingHours)
    rate_limits: RateLimits = field(default_factory=RateLimits)
    
    # Security settings
    validate_certificates: bool = True
    enable_logging: bool = True
    log_level: str = "INFO"
    
    # Advanced settings
    enable_circuit_breaker: bool = True
    circuit_breaker_threshold: int = 5
    enable_order_validation: bool = True
    max_order_size: int = 10000
    
    @classmethod
    def from_environment(cls) -> 'IBKRConnectionConfig':
        """Create configuration from environment variables."""
        config = cls()
        
        # Basic connection settings
        config.host = os.getenv('IB_HOST', config.host)
        config.port = int(os.getenv('IB_PORT', str(config.port)))
        config.client_id = int(os.getenv('IB_CLIENT_ID', str(config.client_id)))
        
        # Environment detection
        env_str = os.getenv('IB_ENVIRONMENT', 'paper').lower()
        if env_str in ['live', 'production']:
            config.environment = IBKREnvironment.LIVE
            config.port = 7496  # Default live port
        elif env_str in ['paper', 'demo']:
            config.environment = IBKREnvironment.PAPER
            config.port = 7497  # Default paper port
        
        # Market data type
        config.market_data_type = int(os.getenv('MARKET_DATA_TYPE', str(config.market_data_type)))
        
        # Timeout settings
        config.connection_timeout = int(os.getenv('IB_CONNECTION_TIMEOUT', str(config.connection_timeout)))
        config.request_timeout = int(os.getenv('IB_REQUEST_TIMEOUT', str(config.request_timeout)))
        
        # Retry settings
        config.auto_reconnect = os.getenv('IB_AUTO_RECONNECT', 'true').lower() == 'true'
        config.max_reconnect_attempts = int(os.getenv('IB_MAX_RECONNECT_ATTEMPTS', str(config.max_reconnect_attempts)))
        
        # Trading settings
        config.use_rth_only = os.getenv('IB_USE_RTH_ONLY', 'true').lower() == 'true'
        
        # Logging
        config.enable_logging = os.getenv('IB_ENABLE_LOGGING', 'true').lower() == 'true'
        config.log_level = os.getenv('IB_LOG_LEVEL', config.log_level).upper()
        
        return config
    
    def validate(self) -> List[str]:
        """
        Validate configuration settings.
        
        Returns:
            List of validation errors (empty if valid)
        """
        errors = []
        
        # Validate host
        if not self.host:
            errors.append("Host cannot be empty")
        
        # Validate port
        if not (1 <= self.port <= 65535):
            errors.append(f"Port {self.port} is not valid (must be 1-65535)")
        
        # Validate client ID
        if not (1 <= self.client_id <= 32):
            errors.append(f"Client ID {self.client_id} is not valid (must be 1-32)")
        
        # Validate timeouts
        if self.connection_timeout <= 0:
            errors.append("Connection timeout must be positive")
        
        if self.request_timeout <= 0:
            errors.append("Request timeout must be positive")
        
        # Validate market data type
        if self.market_data_type not in [1, 2, 3, 4]:
            errors.append(f"Market data type {self.market_data_type} is not valid (must be 1-4)")
        
        # Validate retry settings
        if self.max_reconnect_attempts < 0:
            errors.append("Max reconnect attempts cannot be negative")
        
        if self.reconnect_delay <= 0:
            errors.append("Reconnect delay must be positive")
        
        return errors
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary."""
        return {
            'host': self.host,
            'port': self.port,
            'client_id': self.client_id,
            'environment': self.environment.value,
            'connection_type': self.connection_type.value,
            'connection_timeout': self.connection_timeout,
            'request_timeout': self.request_timeout,
            'heartbeat_interval': self.heartbeat_interval,
            'auto_reconnect': self.auto_reconnect,
            'max_reconnect_attempts': self.max_reconnect_attempts,
            'reconnect_delay': self.reconnect_delay,
            'exponential_backoff': self.exponential_backoff,
            'market_data_type': self.market_data_type,
            'use_rth_only': self.use_rth_only,
            'validate_certificates': self.validate_certificates,
            'enable_logging': self.enable_logging,
            'log_level': self.log_level,
            'enable_circuit_breaker': self.enable_circuit_breaker,
            'circuit_breaker_threshold': self.circuit_breaker_threshold,
            'enable_order_validation': self.enable_order_validation,
            'max_order_size': self.max_order_size
        }


class IBKRConfigManager:
    """
    IBKR configuration manager with environment detection and validation.
    """
    
    def __init__(self):
        self.config: Optional[IBKRConnectionConfig] = None
        self.last_validation: Optional[datetime] = None
        self.validation_errors: List[str] = []
        
    def load_config(self, config_path: Optional[str] = None) -> IBKRConnectionConfig:
        """
        Load IBKR configuration.
        
        Args:
            config_path: Optional path to configuration file
            
        Returns:
            IBKR configuration object
        """
        try:
            # Load from environment variables
            self.config = IBKRConnectionConfig.from_environment()
            
            # Validate configuration
            self.validation_errors = self.config.validate()
            self.last_validation = datetime.now()
            
            if self.validation_errors:
                logger.warning(f"Configuration validation errors: {self.validation_errors}")
            else:
                logger.info("IBKR configuration loaded and validated successfully")
            
            # Log configuration (without sensitive data)
            self._log_config()
            
            return self.config
            
        except Exception as e:
            logger.error(f"Error loading IBKR configuration: {e}")
            raise
    
    def get_config(self) -> IBKRConnectionConfig:
        """Get current configuration."""
        if self.config is None:
            self.config = self.load_config()
        return self.config
    
    def reload_config(self) -> IBKRConnectionConfig:
        """Reload configuration from environment."""
        self.config = None
        return self.load_config()
    
    async def test_connection(self, config: Optional[IBKRConnectionConfig] = None) -> Dict[str, Any]:
        """
        Test IBKR connection with current or provided configuration.
        
        Args:
            config: Optional configuration to test
            
        Returns:
            Connection test results
        """
        test_config = config or self.get_config()
        
        result = {
            'success': False,
            'host_reachable': False,
            'port_open': False,
            'connection_time': None,
            'error': None,
            'timestamp': datetime.now().isoformat()
        }
        
        try:
            # Test host reachability
            start_time = datetime.now()
            
            # Test if host is reachable
            try:
                socket.gethostbyname(test_config.host)
                result['host_reachable'] = True
            except socket.gaierror as e:
                result['error'] = f"Host not reachable: {e}"
                return result
            
            # Test if port is open
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(test_config.connection_timeout)
                
                connection_result = sock.connect_ex((test_config.host, test_config.port))
                sock.close()
                
                if connection_result == 0:
                    result['port_open'] = True
                    result['success'] = True
                else:
                    result['error'] = f"Port {test_config.port} not open"
                
            except Exception as e:
                result['error'] = f"Port test failed: {e}"
            
            end_time = datetime.now()
            result['connection_time'] = (end_time - start_time).total_seconds()
            
        except Exception as e:
            result['error'] = f"Connection test failed: {e}"
        
        return result
    
    def detect_environment(self) -> IBKREnvironment:
        """
        Detect IBKR environment based on configuration.
        
        Returns:
            Detected environment
        """
        config = self.get_config()
        
        # Check port numbers (common convention)
        if config.port == 7496:
            return IBKREnvironment.LIVE
        elif config.port == 7497:
            return IBKREnvironment.PAPER
        
        # Check environment variable
        env_var = os.getenv('IB_ENVIRONMENT', '').lower()
        if env_var in ['live', 'production']:
            return IBKREnvironment.LIVE
        elif env_var in ['paper', 'demo']:
            return IBKREnvironment.PAPER
        
        # Default to paper trading for safety
        return IBKREnvironment.PAPER
    
    def is_market_hours(self, check_pre_post: bool = False) -> bool:
        """
        Check if current time is within market hours.
        
        Args:
            check_pre_post: Include pre-market and after-hours
            
        Returns:
            True if within market hours
        """
        config = self.get_config()
        now = datetime.now().time()
        
        if check_pre_post:
            # Include pre-market and after-hours
            return (config.trading_hours.pre_market_start <= now <= 
                   config.trading_hours.after_hours_end)
        else:
            # Regular trading hours only
            return (config.trading_hours.market_open <= now <= 
                   config.trading_hours.market_close)
    
    def get_recommended_settings(self, environment: IBKREnvironment) -> Dict[str, Any]:
        """
        Get recommended settings for an environment.
        
        Args:
            environment: Target environment
            
        Returns:
            Recommended settings
        """
        if environment == IBKREnvironment.LIVE:
            return {
                'port': 7496,
                'market_data_type': 1,  # Live data
                'auto_reconnect': True,
                'max_reconnect_attempts': 3,
                'enable_order_validation': True,
                'max_order_size': 1000,  # Conservative
                'enable_circuit_breaker': True,
                'circuit_breaker_threshold': 3
            }
        else:  # PAPER
            return {
                'port': 7497,
                'market_data_type': 4,  # Delayed-frozen data
                'auto_reconnect': True,
                'max_reconnect_attempts': 5,
                'enable_order_validation': False,
                'max_order_size': 10000,
                'enable_circuit_breaker': True,
                'circuit_breaker_threshold': 5
            }
    
    def get_status(self) -> Dict[str, Any]:
        """Get configuration manager status."""
        return {
            'config_loaded': self.config is not None,
            'last_validation': self.last_validation.isoformat() if self.last_validation else None,
            'validation_errors': self.validation_errors,
            'current_environment': self.detect_environment().value if self.config else None,
            'market_hours': self.is_market_hours() if self.config else None,
            'config_summary': {
                'host': self.config.host if self.config else None,
                'port': self.config.port if self.config else None,
                'client_id': self.config.client_id if self.config else None,
                'environment': self.config.environment.value if self.config else None
            } if self.config else None
        }
    
    def _log_config(self):
        """Log configuration summary (without sensitive data)."""
        if not self.config:
            return
        
        logger.info(f"IBKR Configuration Summary:")
        logger.info(f"  Environment: {self.config.environment.value}")
        logger.info(f"  Connection: {self.config.host}:{self.config.port}")
        logger.info(f"  Client ID: {self.config.client_id}")
        logger.info(f"  Market Data Type: {self.config.market_data_type}")
        logger.info(f"  Auto Reconnect: {self.config.auto_reconnect}")
        logger.info(f"  Request Timeout: {self.config.request_timeout}s")


# Global configuration manager instance
ibkr_config_manager = IBKRConfigManager()
