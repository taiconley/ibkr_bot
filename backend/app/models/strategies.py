"""
Strategy models for strategy definitions, backtests, trades, and live trading.
"""

from datetime import datetime, date
from decimal import Decimal
from typing import Optional, Dict, Any, List
from sqlalchemy import (
    String, Integer, BigInteger, Boolean, DateTime, Date, 
    Numeric, Text, JSON, Index, ForeignKey
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import JSONB

from .base import Base, TimestampMixin


class StrategyDefinition(Base, TimestampMixin):
    """Strategy definitions and configurations."""
    
    __tablename__ = "strategy_definitions"
    __table_args__ = {'schema': 'strategies'}
    
    strategy_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    description: Mapped[Optional[str]] = mapped_column(Text)
    version: Mapped[str] = mapped_column(String(20), default='1.0')
    parameters: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB)  # Strategy parameters as JSON
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # Relationships
    backtests = relationship("StrategyBacktest", back_populates="strategy")
    trades = relationship("StrategyTrade", back_populates="strategy")
    signals = relationship("StrategySignal", back_populates="strategy")
    positions = relationship("PortfolioPosition", back_populates="strategy")
    deployments = relationship("StrategyDeployment", back_populates="strategy")


class StrategyBacktest(Base):
    """Strategy backtests and results."""
    
    __tablename__ = "strategy_backtests"
    __table_args__ = {'schema': 'strategies'}
    
    backtest_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    strategy_id: Mapped[int] = mapped_column(Integer, ForeignKey('strategies.strategy_definitions.strategy_id'), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    initial_capital: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    final_capital: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 2))
    total_return: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4))
    max_drawdown: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4))
    sharpe_ratio: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4))
    win_rate: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4))
    total_trades: Mapped[Optional[int]] = mapped_column(Integer)
    parameters: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB)  # Backtest-specific parameters
    results: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB)  # Detailed backtest results
    status: Mapped[str] = mapped_column(String(20), default='PENDING')  # PENDING, RUNNING, COMPLETED, FAILED
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default="CURRENT_TIMESTAMP")
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Relationships
    strategy = relationship("StrategyDefinition", back_populates="backtests")
    trades = relationship("StrategyTrade", back_populates="backtest")


class StrategyTrade(Base):
    """Strategy trades (for backtesting and live trading)."""
    
    __tablename__ = "strategy_trades"
    __table_args__ = (
        Index('idx_strategy_trades_strategy_time', 'strategy_id', 'entry_time'),
        Index('idx_strategy_trades_backtest', 'backtest_id'),
        Index('idx_strategy_trades_symbol', 'symbol_id'),
        {'schema': 'strategies'}
    )
    
    trade_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    strategy_id: Mapped[int] = mapped_column(Integer, ForeignKey('strategies.strategy_definitions.strategy_id'), nullable=False)
    backtest_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey('strategies.strategy_backtests.backtest_id'))
    symbol_id: Mapped[int] = mapped_column(Integer, ForeignKey('market_data.symbols.symbol_id'), nullable=False)
    trade_type: Mapped[str] = mapped_column(String(10), nullable=False)  # 'BUY', 'SELL'
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    entry_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    entry_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    exit_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4))
    exit_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    pnl: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4))
    pnl_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4))
    commission: Mapped[Decimal] = mapped_column(Numeric(8, 4), default=0)
    status: Mapped[str] = mapped_column(String(20), default='OPEN')  # OPEN, CLOSED, CANCELLED
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default="CURRENT_TIMESTAMP")
    
    # Relationships
    strategy = relationship("StrategyDefinition", back_populates="trades")
    backtest = relationship("StrategyBacktest", back_populates="trades")


class StrategySignal(Base):
    """Strategy signals generated by trading strategies."""
    
    __tablename__ = "strategy_signals"
    __table_args__ = (
        Index('idx_strategy_signals_strategy_time', 'strategy_id', 'timestamp_utc'),
        Index('idx_strategy_signals_symbol_time', 'symbol_id', 'timestamp_utc'),
        Index('idx_strategy_signals_type', 'signal_type'),
        {'schema': 'strategies'}
    )
    
    signal_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    strategy_id: Mapped[int] = mapped_column(Integer, ForeignKey('strategies.strategy_definitions.strategy_id'), nullable=False)
    symbol_id: Mapped[int] = mapped_column(Integer, ForeignKey('market_data.symbols.symbol_id'), nullable=False)
    signal_type: Mapped[str] = mapped_column(String(10), nullable=False)  # 'BUY', 'SELL', 'HOLD'
    signal_strength: Mapped[Optional[Decimal]] = mapped_column(Numeric(4, 2))  # 0.0 to 1.0
    confidence: Mapped[Optional[Decimal]] = mapped_column(Numeric(4, 2))  # 0.0 to 1.0
    price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4))
    timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    signal_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB)  # Additional signal data
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default="CURRENT_TIMESTAMP")
    
    # Relationships
    strategy = relationship("StrategyDefinition", back_populates="signals")


class PortfolioPosition(Base):
    """Portfolio positions for strategies."""
    
    __tablename__ = "portfolio_positions"
    __table_args__ = (
        Index('idx_portfolio_positions_strategy', 'strategy_id'),
        Index('idx_portfolio_positions_symbol', 'symbol_id'),
        Index('idx_portfolio_positions_updated', 'last_updated'),
        {'schema': 'strategies'}
    )
    
    position_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    strategy_id: Mapped[int] = mapped_column(Integer, ForeignKey('strategies.strategy_definitions.strategy_id'), nullable=False)
    symbol_id: Mapped[int] = mapped_column(Integer, ForeignKey('market_data.symbols.symbol_id'), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    avg_entry_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    current_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4))
    unrealized_pnl: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4))
    realized_pnl: Mapped[Decimal] = mapped_column(Numeric(12, 4), default=0)
    position_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 2))
    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default="CURRENT_TIMESTAMP")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default="CURRENT_TIMESTAMP")
    
    # Relationships
    strategy = relationship("StrategyDefinition", back_populates="positions")


class StrategyDeployment(Base, TimestampMixin):
    """Strategy deployments for live trading."""
    
    __tablename__ = "strategy_deployments"
    __table_args__ = (
        Index('idx_strategy_deployments_strategy', 'strategy_id'),
        Index('idx_strategy_deployments_status', 'status'),
        Index('idx_strategy_deployments_created', 'created_at'),
        {'schema': 'strategies'}
    )
    
    deployment_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    strategy_id: Mapped[int] = mapped_column(Integer, ForeignKey('strategies.strategy_definitions.strategy_id'), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default='INACTIVE')  # INACTIVE, ACTIVE, PAUSED, STOPPED
    allocated_capital: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    current_capital: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 2))
    max_drawdown_limit: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4))
    daily_loss_limit: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 2))
    symbols: Mapped[Optional[List[str]]] = mapped_column(JSONB)  # Array of symbols to trade
    risk_parameters: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB)
    
    # Relationships
    strategy = relationship("StrategyDefinition", back_populates="deployments")
    orders = relationship("Order", back_populates="deployment")
    risk_events = relationship("RiskEvent", back_populates="deployment")


class Order(Base):
    """Orders for live trading."""
    
    __tablename__ = "orders"
    __table_args__ = (
        Index('idx_orders_deployment', 'deployment_id'),
        Index('idx_orders_symbol', 'symbol_id'),
        Index('idx_orders_status', 'status'),
        Index('idx_orders_created', 'created_at'),
        Index('idx_orders_ibkr_id', 'ibkr_order_id'),
        {'schema': 'strategies'}
    )
    
    order_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    deployment_id: Mapped[int] = mapped_column(Integer, ForeignKey('strategies.strategy_deployments.deployment_id'), nullable=False)
    symbol_id: Mapped[int] = mapped_column(Integer, ForeignKey('market_data.symbols.symbol_id'), nullable=False)
    order_type: Mapped[str] = mapped_column(String(20), nullable=False)  # 'MARKET', 'LIMIT', 'STOP', 'STOP_LIMIT'
    side: Mapped[str] = mapped_column(String(10), nullable=False)  # 'BUY', 'SELL'
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4))
    stop_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4))
    time_in_force: Mapped[str] = mapped_column(String(10), default='DAY')  # 'DAY', 'GTC', 'IOC', 'FOK'
    status: Mapped[str] = mapped_column(String(20), default='PENDING')  # PENDING, SUBMITTED, FILLED, CANCELLED, REJECTED
    filled_quantity: Mapped[int] = mapped_column(Integer, default=0)
    avg_fill_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4))
    commission: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4))
    ibkr_order_id: Mapped[Optional[int]] = mapped_column(Integer)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    filled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default="CURRENT_TIMESTAMP")
    
    # Relationships
    deployment = relationship("StrategyDeployment", back_populates="orders")


class PerformanceMetric(Base):
    """Performance metrics for backtests and deployments."""
    
    __tablename__ = "performance_metrics"
    __table_args__ = (
        Index('idx_performance_metrics_entity', 'entity_type', 'entity_id'),
        Index('idx_performance_metrics_date', 'metric_date'),
        Index('idx_performance_metrics_entity_date', 'entity_type', 'entity_id', 'metric_date'),
        {'schema': 'strategies'}
    )
    
    metric_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(20), nullable=False)  # 'BACKTEST', 'DEPLOYMENT'
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)  # backtest_id or deployment_id
    metric_date: Mapped[date] = mapped_column(Date, nullable=False)
    total_return: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4))
    daily_return: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4))
    cumulative_return: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4))
    volatility: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4))
    sharpe_ratio: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4))
    max_drawdown: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4))
    win_rate: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4))
    profit_factor: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4))
    total_trades: Mapped[Optional[int]] = mapped_column(Integer)
    portfolio_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default="CURRENT_TIMESTAMP")


class RiskEvent(Base):
    """Risk events for monitoring and alerts."""
    
    __tablename__ = "risk_events"
    __table_args__ = (
        Index('idx_risk_events_deployment', 'deployment_id'),
        Index('idx_risk_events_type', 'event_type'),
        Index('idx_risk_events_severity', 'severity'),
        Index('idx_risk_events_resolved', 'resolved'),
        Index('idx_risk_events_created', 'created_at'),
        {'schema': 'strategies'}
    )
    
    event_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    deployment_id: Mapped[int] = mapped_column(Integer, ForeignKey('strategies.strategy_deployments.deployment_id'), nullable=False)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)  # 'DRAWDOWN_LIMIT', 'DAILY_LOSS_LIMIT', 'POSITION_SIZE_LIMIT'
    severity: Mapped[str] = mapped_column(String(20), nullable=False)  # 'WARNING', 'CRITICAL'
    description: Mapped[Optional[str]] = mapped_column(Text)
    current_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 2))
    limit_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 2))
    action_taken: Mapped[Optional[str]] = mapped_column(String(100))  # 'POSITION_REDUCED', 'STRATEGY_PAUSED', 'ALERT_SENT'
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default="CURRENT_TIMESTAMP")
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Relationships
    deployment = relationship("StrategyDeployment", back_populates="risk_events")
