"""
Configuration management for the IBKR Trading Platform.

This module handles all configuration settings using environment variables
with sensible defaults and validation.
"""

import os
from typing import List, Optional
from pydantic import field_validator
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings with environment variable support."""
    
    # Application settings
    APP_NAME: str = "IBKR Trading Platform"
    VERSION: str = "1.0.0"
    DEBUG: bool = False
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    # CORS settings
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    
    # Database settings
    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_NAME: str = "ibkr_data"
    DB_USER: str = "ibkr_user"
    DB_PASSWORD: str = "ibkr_password"
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 0
    
    # Redis settings
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: Optional[str] = None
    REDIS_POOL_SIZE: int = 10
    
    # IBKR connection settings
    IB_HOST: str = "127.0.0.1"
    IB_PORT: int = 7497
    IB_CLIENT_ID: int = 1
    IB_TIMEOUT: int = 10
    IB_RECONNECT_ATTEMPTS: int = 3
    IB_RECONNECT_DELAY: int = 5
    
    # Market data settings
    MARKET_DATA_TYPE: int = 1  # 1=live, 3=delayed, 4=delayed-frozen
    DEFAULT_BAR_SIZE: str = "5 mins"
    DEFAULT_DURATION: str = "1 D"
    MAX_CONCURRENT_REQUESTS: int = 50
    
    # Strategy settings
    MAX_STRATEGIES_PER_USER: int = 100
    STRATEGY_EXECUTION_TIMEOUT: int = 30
    
    # Backtesting settings
    DEFAULT_INITIAL_CAPITAL: float = 100000.0
    DEFAULT_COMMISSION: float = 0.005
    MAX_BACKTEST_DURATION_DAYS: int = 3650  # 10 years
    
    # Security settings
    SECRET_KEY: str = "dev-secret-key-at-least-32-characters-long-change-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # Rate limiting
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW: int = 60  # seconds
    
    # Logging settings
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    LOG_FILE: Optional[str] = None
    
    # File storage settings
    DATA_DIRECTORY: str = "./data"
    LOG_DIRECTORY: str = "./logs"
    TEMP_DIRECTORY: str = "./temp"
    
    @property
    def allowed_origins_list(self) -> List[str]:
        """Get ALLOWED_ORIGINS as a list."""
        if not self.ALLOWED_ORIGINS:
            return ["http://localhost:3000", "http://127.0.0.1:3000"]
        if isinstance(self.ALLOWED_ORIGINS, str):
            if "," in self.ALLOWED_ORIGINS:
                return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",") if origin.strip()]
            return [self.ALLOWED_ORIGINS.strip()]
        return self.ALLOWED_ORIGINS
    
    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, v):
        """Validate that secret key is provided."""
        if not v:
            raise ValueError("SECRET_KEY must be provided")
        if len(v) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters long")
        return v
    
    @property
    def database_url(self) -> str:
        """Construct database URL for SQLAlchemy."""
        return f"postgresql+asyncpg://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
    
    @property
    def redis_url(self) -> str:
        """Construct Redis URL."""
        auth = f":{self.REDIS_PASSWORD}@" if self.REDIS_PASSWORD else ""
        return f"redis://{auth}{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
    
    model_config = {
        "env_file": ".env",
        "case_sensitive": True
    }


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Global settings instance
settings = get_settings()
