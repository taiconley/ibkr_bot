"""Add enhanced schema tables for trading platform

Revision ID: 001_enhanced_schema
Revises: 
Create Date: 2025-09-11 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001_enhanced_schema'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add new tables for enhanced trading platform functionality."""
    
    # Strategy signals table
    op.create_table(
        'strategy_signals',
        sa.Column('signal_id', sa.BigInteger(), nullable=False),
        sa.Column('strategy_id', sa.Integer(), nullable=False),
        sa.Column('symbol_id', sa.Integer(), nullable=False),
        sa.Column('signal_type', sa.VARCHAR(10), nullable=False),  # 'BUY', 'SELL', 'HOLD'
        sa.Column('signal_strength', sa.DECIMAL(4, 2), nullable=True),  # 0.0 to 1.0
        sa.Column('confidence', sa.DECIMAL(4, 2), nullable=True),  # 0.0 to 1.0
        sa.Column('price', sa.DECIMAL(12, 4), nullable=True),
        sa.Column('timestamp_utc', postgresql.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('signal_metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
        sa.ForeignKeyConstraint(['strategy_id'], ['strategies.strategy_definitions.strategy_id'], ),
        sa.ForeignKeyConstraint(['symbol_id'], ['market_data.symbols.symbol_id'], ),
        sa.PrimaryKeyConstraint('signal_id'),
        schema='strategies'
    )
    
    # Add sequence for strategy_signals
    op.execute("CREATE SEQUENCE IF NOT EXISTS strategies.strategy_signals_signal_id_seq OWNED BY strategies.strategy_signals.signal_id")
    op.execute("ALTER TABLE strategies.strategy_signals ALTER COLUMN signal_id SET DEFAULT nextval('strategies.strategy_signals_signal_id_seq')")

    # Portfolio positions table
    op.create_table(
        'portfolio_positions',
        sa.Column('position_id', sa.BigInteger(), nullable=False),
        sa.Column('strategy_id', sa.Integer(), nullable=False),
        sa.Column('symbol_id', sa.Integer(), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('avg_entry_price', sa.DECIMAL(12, 4), nullable=False),
        sa.Column('current_price', sa.DECIMAL(12, 4), nullable=True),
        sa.Column('unrealized_pnl', sa.DECIMAL(12, 4), nullable=True),
        sa.Column('realized_pnl', sa.DECIMAL(12, 4), server_default=sa.text('0'), nullable=True),
        sa.Column('position_value', sa.DECIMAL(15, 2), nullable=True),
        sa.Column('last_updated', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
        sa.Column('created_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
        sa.ForeignKeyConstraint(['strategy_id'], ['strategies.strategy_definitions.strategy_id'], ),
        sa.ForeignKeyConstraint(['symbol_id'], ['market_data.symbols.symbol_id'], ),
        sa.PrimaryKeyConstraint('position_id'),
        schema='strategies'
    )
    
    # Add sequence for portfolio_positions
    op.execute("CREATE SEQUENCE IF NOT EXISTS strategies.portfolio_positions_position_id_seq OWNED BY strategies.portfolio_positions.position_id")
    op.execute("ALTER TABLE strategies.portfolio_positions ALTER COLUMN position_id SET DEFAULT nextval('strategies.portfolio_positions_position_id_seq')")

    # Strategy deployments table (for live trading)
    op.create_table(
        'strategy_deployments',
        sa.Column('deployment_id', sa.Integer(), nullable=False),
        sa.Column('strategy_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.VARCHAR(100), nullable=False),
        sa.Column('status', sa.VARCHAR(20), server_default=sa.text("'INACTIVE'"), nullable=True),  # INACTIVE, ACTIVE, PAUSED, STOPPED
        sa.Column('allocated_capital', sa.DECIMAL(15, 2), nullable=False),
        sa.Column('current_capital', sa.DECIMAL(15, 2), nullable=True),
        sa.Column('max_drawdown_limit', sa.DECIMAL(8, 4), nullable=True),
        sa.Column('daily_loss_limit', sa.DECIMAL(15, 2), nullable=True),
        sa.Column('symbols', postgresql.JSONB(astext_type=sa.Text()), nullable=True),  # Array of symbols to trade
        sa.Column('risk_parameters', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
        sa.Column('updated_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
        sa.ForeignKeyConstraint(['strategy_id'], ['strategies.strategy_definitions.strategy_id'], ),
        sa.PrimaryKeyConstraint('deployment_id'),
        schema='strategies'
    )

    # Orders table (for live trading)
    op.create_table(
        'orders',
        sa.Column('order_id', sa.BigInteger(), nullable=False),
        sa.Column('deployment_id', sa.Integer(), nullable=False),
        sa.Column('symbol_id', sa.Integer(), nullable=False),
        sa.Column('order_type', sa.VARCHAR(20), nullable=False),  # 'MARKET', 'LIMIT', 'STOP', 'STOP_LIMIT'
        sa.Column('side', sa.VARCHAR(10), nullable=False),  # 'BUY', 'SELL'
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('price', sa.DECIMAL(12, 4), nullable=True),
        sa.Column('stop_price', sa.DECIMAL(12, 4), nullable=True),
        sa.Column('time_in_force', sa.VARCHAR(10), server_default=sa.text("'DAY'"), nullable=True),  # 'DAY', 'GTC', 'IOC', 'FOK'
        sa.Column('status', sa.VARCHAR(20), server_default=sa.text("'PENDING'"), nullable=True),  # PENDING, SUBMITTED, FILLED, CANCELLED, REJECTED
        sa.Column('filled_quantity', sa.Integer(), server_default=sa.text('0'), nullable=True),
        sa.Column('avg_fill_price', sa.DECIMAL(12, 4), nullable=True),
        sa.Column('commission', sa.DECIMAL(8, 4), nullable=True),
        sa.Column('ibkr_order_id', sa.Integer(), nullable=True),
        sa.Column('submitted_at', postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.Column('filled_at', postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.Column('created_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
        sa.ForeignKeyConstraint(['deployment_id'], ['strategies.strategy_deployments.deployment_id'], ),
        sa.ForeignKeyConstraint(['symbol_id'], ['market_data.symbols.symbol_id'], ),
        sa.PrimaryKeyConstraint('order_id'),
        schema='strategies'
    )
    
    # Add sequence for orders
    op.execute("CREATE SEQUENCE IF NOT EXISTS strategies.orders_order_id_seq OWNED BY strategies.orders.order_id")
    op.execute("ALTER TABLE strategies.orders ALTER COLUMN order_id SET DEFAULT nextval('strategies.orders_order_id_seq')")

    # Performance metrics table
    op.create_table(
        'performance_metrics',
        sa.Column('metric_id', sa.BigInteger(), nullable=False),
        sa.Column('entity_type', sa.VARCHAR(20), nullable=False),  # 'BACKTEST', 'DEPLOYMENT'
        sa.Column('entity_id', sa.Integer(), nullable=False),  # backtest_id or deployment_id
        sa.Column('metric_date', sa.Date(), nullable=False),
        sa.Column('total_return', sa.DECIMAL(8, 4), nullable=True),
        sa.Column('daily_return', sa.DECIMAL(8, 4), nullable=True),
        sa.Column('cumulative_return', sa.DECIMAL(8, 4), nullable=True),
        sa.Column('volatility', sa.DECIMAL(8, 4), nullable=True),
        sa.Column('sharpe_ratio', sa.DECIMAL(8, 4), nullable=True),
        sa.Column('max_drawdown', sa.DECIMAL(8, 4), nullable=True),
        sa.Column('win_rate', sa.DECIMAL(8, 4), nullable=True),
        sa.Column('profit_factor', sa.DECIMAL(8, 4), nullable=True),
        sa.Column('total_trades', sa.Integer(), nullable=True),
        sa.Column('portfolio_value', sa.DECIMAL(15, 2), nullable=True),
        sa.Column('created_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
        sa.PrimaryKeyConstraint('metric_id'),
        schema='strategies'
    )
    
    # Add sequence for performance_metrics
    op.execute("CREATE SEQUENCE IF NOT EXISTS strategies.performance_metrics_metric_id_seq OWNED BY strategies.performance_metrics.metric_id")
    op.execute("ALTER TABLE strategies.performance_metrics ALTER COLUMN metric_id SET DEFAULT nextval('strategies.performance_metrics_metric_id_seq')")

    # Risk events table
    op.create_table(
        'risk_events',
        sa.Column('event_id', sa.BigInteger(), nullable=False),
        sa.Column('deployment_id', sa.Integer(), nullable=False),
        sa.Column('event_type', sa.VARCHAR(50), nullable=False),  # 'DRAWDOWN_LIMIT', 'DAILY_LOSS_LIMIT', 'POSITION_SIZE_LIMIT'
        sa.Column('severity', sa.VARCHAR(20), nullable=False),  # 'WARNING', 'CRITICAL'
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('current_value', sa.DECIMAL(15, 2), nullable=True),
        sa.Column('limit_value', sa.DECIMAL(15, 2), nullable=True),
        sa.Column('action_taken', sa.VARCHAR(100), nullable=True),  # 'POSITION_REDUCED', 'STRATEGY_PAUSED', 'ALERT_SENT'
        sa.Column('resolved', sa.Boolean(), server_default=sa.text('false'), nullable=True),
        sa.Column('created_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
        sa.Column('resolved_at', postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['deployment_id'], ['strategies.strategy_deployments.deployment_id'], ),
        sa.PrimaryKeyConstraint('event_id'),
        schema='strategies'
    )
    
    # Add sequence for risk_events
    op.execute("CREATE SEQUENCE IF NOT EXISTS strategies.risk_events_event_id_seq OWNED BY strategies.risk_events.event_id")
    op.execute("ALTER TABLE strategies.risk_events ALTER COLUMN event_id SET DEFAULT nextval('strategies.risk_events_event_id_seq')")


def downgrade() -> None:
    """Remove the enhanced schema tables."""
    
    # Drop tables in reverse order to handle foreign key constraints
    op.drop_table('risk_events', schema='strategies')
    op.drop_table('performance_metrics', schema='strategies')
    op.drop_table('orders', schema='strategies')
    op.drop_table('strategy_deployments', schema='strategies')
    op.drop_table('portfolio_positions', schema='strategies')
    op.drop_table('strategy_signals', schema='strategies')
    
    # Drop sequences
    op.execute("DROP SEQUENCE IF EXISTS strategies.risk_events_event_id_seq")
    op.execute("DROP SEQUENCE IF EXISTS strategies.performance_metrics_metric_id_seq")
    op.execute("DROP SEQUENCE IF EXISTS strategies.orders_order_id_seq")
    op.execute("DROP SEQUENCE IF EXISTS strategies.portfolio_positions_position_id_seq")
    op.execute("DROP SEQUENCE IF EXISTS strategies.strategy_signals_signal_id_seq")
