"""
System models for configuration, logging, and monitoring.
"""

from datetime import datetime
from typing import Optional, Any
from sqlalchemy import String, Integer, BigInteger, DateTime, Text, Index
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, TimestampMixin


class DataIngestionLog(Base):
    """Data ingestion logging and monitoring."""
    
    __tablename__ = "data_ingestion_log"
    __table_args__ = (
        Index('idx_data_ingestion_log_type_time', 'data_type', 'created_at'),
        Index('idx_data_ingestion_log_status', 'status'),
        {'schema': 'system'}
    )
    
    log_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    data_type: Mapped[str] = mapped_column(String(50), nullable=False)  # 'real_time_ticks', 'historical_bars', etc.
    symbol: Mapped[Optional[str]] = mapped_column(String(20))
    start_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    records_processed: Mapped[int] = mapped_column(Integer, default=0)
    records_inserted: Mapped[int] = mapped_column(Integer, default=0)
    records_updated: Mapped[int] = mapped_column(Integer, default=0)
    records_failed: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default='STARTED')  # STARTED, COMPLETED, FAILED
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default="CURRENT_TIMESTAMP")
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class SystemConfig(Base, TimestampMixin):
    """System configuration key-value store."""
    
    __tablename__ = "system_config"
    __table_args__ = {'schema': 'system'}
    
    config_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    value: Mapped[Optional[str]] = mapped_column(Text)
    description: Mapped[Optional[str]] = mapped_column(Text)
    config_type: Mapped[str] = mapped_column(String(20), default='STRING')  # STRING, INTEGER, BOOLEAN, JSON
    
    def get_typed_value(self) -> Any:
        """Return the value converted to the appropriate type."""
        if self.value is None:
            return None
        
        if self.config_type == 'INTEGER':
            return int(self.value)
        elif self.config_type == 'BOOLEAN':
            return self.value.lower() in ('true', '1', 'yes', 'on')
        elif self.config_type == 'JSON':
            import json
            return json.loads(self.value)
        else:  # STRING
            return self.value
    
    def set_typed_value(self, value: Any) -> None:
        """Set the value from a typed value."""
        if value is None:
            self.value = None
            return
        
        if self.config_type == 'JSON':
            import json
            self.value = json.dumps(value)
        else:
            self.value = str(value)
