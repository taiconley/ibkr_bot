"""
Market data models for symbols, real-time data, and historical data.
"""

from datetime import datetime, date
from decimal import Decimal
from typing import Optional
from sqlalchemy import (
    String, Integer, BigInteger, Boolean, DateTime, Date, 
    Numeric, Text, Index, UniqueConstraint, ForeignKey
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin


class Symbol(Base, TimestampMixin):
    """Symbols/Instruments reference table."""
    
    __tablename__ = "symbols"
    __table_args__ = (
        UniqueConstraint('symbol', 'exchange', 'currency', name='unique_symbol_exchange'),
        Index('idx_symbols_symbol', 'symbol'),
        Index('idx_symbols_active', 'active'),
        {'schema': 'market_data'}
    )
    
    symbol_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    exchange: Mapped[str] = mapped_column(String(20), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    primary_exchange: Mapped[Optional[str]] = mapped_column(String(20))
    security_type: Mapped[str] = mapped_column(String(10), default='STK')
    description: Mapped[Optional[str]] = mapped_column(Text)
    sector: Mapped[Optional[str]] = mapped_column(String(50))
    industry: Mapped[Optional[str]] = mapped_column(String(100))
    market_cap: Mapped[Optional[int]] = mapped_column(BigInteger)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # Relationships
    real_time_ticks = relationship("RealTimeTick", back_populates="symbol")
    real_time_quotes = relationship("RealTimeQuote", back_populates="symbol")
    historical_bars = relationship("HistoricalBar", back_populates="symbol")
    daily_bars = relationship("DailyBar", back_populates="symbol")


class RealTimeTick(Base):
    """Real-time tick data (Level 1 market data)."""
    
    __tablename__ = "real_time_ticks"
    __table_args__ = (
        Index('idx_real_time_ticks_symbol_time', 'symbol_id', 'timestamp_utc'),
        Index('idx_real_time_ticks_timestamp', 'timestamp_utc'),
        Index('idx_real_time_ticks_tick_type', 'tick_type'),
        {'schema': 'market_data'}
    )
    
    tick_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    symbol_id: Mapped[int] = mapped_column(Integer, ForeignKey('market_data.symbols.symbol_id'), nullable=False)
    timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    tick_type: Mapped[str] = mapped_column(String(20), nullable=False)  # 'LAST', 'BID', 'ASK', 'VOLUME'
    price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4))
    size: Mapped[Optional[int]] = mapped_column(Integer)
    exchange: Mapped[Optional[str]] = mapped_column(String(10))
    conditions: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default="CURRENT_TIMESTAMP")
    
    # Relationships
    symbol = relationship("Symbol", back_populates="real_time_ticks")


class RealTimeQuote(Base):
    """Real-time quotes (best bid/offer)."""
    
    __tablename__ = "real_time_quotes"
    __table_args__ = (
        Index('idx_real_time_quotes_symbol_time', 'symbol_id', 'timestamp_utc'),
        Index('idx_real_time_quotes_timestamp', 'timestamp_utc'),
        {'schema': 'market_data'}
    )
    
    quote_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    symbol_id: Mapped[int] = mapped_column(Integer, ForeignKey('market_data.symbols.symbol_id'), nullable=False)
    timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    bid_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4))
    bid_size: Mapped[Optional[int]] = mapped_column(Integer)
    ask_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4))
    ask_size: Mapped[Optional[int]] = mapped_column(Integer)
    last_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4))
    last_size: Mapped[Optional[int]] = mapped_column(Integer)
    volume: Mapped[Optional[int]] = mapped_column(BigInteger)
    high: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4))
    low: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4))
    close: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default="CURRENT_TIMESTAMP")
    
    # Relationships
    symbol = relationship("Symbol", back_populates="real_time_quotes")


class HistoricalBar(Base, TimestampMixin):
    """Historical bars (OHLCV data)."""
    
    __tablename__ = "historical_bars"
    __table_args__ = (
        UniqueConstraint('symbol_id', 'timestamp_utc', 'bar_size', 'data_type', name='unique_symbol_timestamp_barsize_datatype'),
        Index('idx_historical_bars_symbol_time', 'symbol_id', 'timestamp_utc'),
        Index('idx_historical_bars_symbol_barsize_time', 'symbol_id', 'bar_size', 'timestamp_utc'),
        Index('idx_historical_bars_timestamp', 'timestamp_utc'),
        Index('idx_historical_bars_barsize', 'bar_size'),
        Index('idx_historical_bars_datatype', 'data_type'),
        {'schema': 'market_data'}
    )
    
    bar_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    symbol_id: Mapped[int] = mapped_column(Integer, ForeignKey('market_data.symbols.symbol_id'), nullable=False)
    timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    bar_size: Mapped[str] = mapped_column(String(20), nullable=False)  # '1 min', '5 mins', '1 hour', '1 day'
    data_type: Mapped[str] = mapped_column(String(20), nullable=False, default='TRADES')  # 'TRADES', 'MIDPOINT', 'BID', 'ASK', etc.
    open_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    high_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    low_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    close_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    volume: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    wap: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4))  # Weighted Average Price
    trade_count: Mapped[int] = mapped_column(Integer, default=0)
    
    # Relationships
    symbol = relationship("Symbol", back_populates="historical_bars")


class DailyBar(Base, TimestampMixin):
    """Daily aggregated data for quick access."""
    
    __tablename__ = "daily_bars"
    __table_args__ = (
        UniqueConstraint('symbol_id', 'trade_date', name='unique_symbol_date'),
        Index('idx_daily_bars_symbol_date', 'symbol_id', 'trade_date'),
        Index('idx_daily_bars_date', 'trade_date'),
        {'schema': 'market_data'}
    )
    
    daily_bar_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol_id: Mapped[int] = mapped_column(Integer, ForeignKey('market_data.symbols.symbol_id'), nullable=False)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)
    open_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    high_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    low_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    close_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    volume: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    wap: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4))
    trade_count: Mapped[int] = mapped_column(Integer, default=0)
    adj_close: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4))  # Adjusted close for splits/dividends
    
    # Relationships
    symbol = relationship("Symbol", back_populates="daily_bars")
