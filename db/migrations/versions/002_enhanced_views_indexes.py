"""Add enhanced views and performance indexes

Revision ID: 002_enhanced_views_indexes
Revises: 001_enhanced_schema
Create Date: 2025-09-11 12:01:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '002_enhanced_views_indexes'
down_revision = '001_enhanced_schema'
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add enhanced views and performance indexes."""
    
    # Add indexes for new tables for performance optimization
    
    # Strategy signals indexes
    op.create_index('idx_strategy_signals_strategy_time', 'strategy_signals', ['strategy_id', 'timestamp_utc'], 
                    schema='strategies', postgresql_using='btree')
    op.create_index('idx_strategy_signals_symbol_time', 'strategy_signals', ['symbol_id', 'timestamp_utc'], 
                    schema='strategies', postgresql_using='btree')
    op.create_index('idx_strategy_signals_type', 'strategy_signals', ['signal_type'], 
                    schema='strategies', postgresql_using='btree')
    
    # Portfolio positions indexes
    op.create_index('idx_portfolio_positions_strategy', 'portfolio_positions', ['strategy_id'], 
                    schema='strategies', postgresql_using='btree')
    op.create_index('idx_portfolio_positions_symbol', 'portfolio_positions', ['symbol_id'], 
                    schema='strategies', postgresql_using='btree')
    op.create_index('idx_portfolio_positions_updated', 'portfolio_positions', ['last_updated'], 
                    schema='strategies', postgresql_using='btree')
    
    # Strategy deployments indexes
    op.create_index('idx_strategy_deployments_strategy', 'strategy_deployments', ['strategy_id'], 
                    schema='strategies', postgresql_using='btree')
    op.create_index('idx_strategy_deployments_status', 'strategy_deployments', ['status'], 
                    schema='strategies', postgresql_using='btree')
    op.create_index('idx_strategy_deployments_created', 'strategy_deployments', ['created_at'], 
                    schema='strategies', postgresql_using='btree')
    
    # Orders indexes
    op.create_index('idx_orders_deployment', 'orders', ['deployment_id'], 
                    schema='strategies', postgresql_using='btree')
    op.create_index('idx_orders_symbol', 'orders', ['symbol_id'], 
                    schema='strategies', postgresql_using='btree')
    op.create_index('idx_orders_status', 'orders', ['status'], 
                    schema='strategies', postgresql_using='btree')
    op.create_index('idx_orders_created', 'orders', ['created_at'], 
                    schema='strategies', postgresql_using='btree')
    op.create_index('idx_orders_ibkr_id', 'orders', ['ibkr_order_id'], 
                    schema='strategies', postgresql_using='btree')
    
    # Performance metrics indexes
    op.create_index('idx_performance_metrics_entity', 'performance_metrics', ['entity_type', 'entity_id'], 
                    schema='strategies', postgresql_using='btree')
    op.create_index('idx_performance_metrics_date', 'performance_metrics', ['metric_date'], 
                    schema='strategies', postgresql_using='btree')
    op.create_index('idx_performance_metrics_entity_date', 'performance_metrics', ['entity_type', 'entity_id', 'metric_date'], 
                    schema='strategies', postgresql_using='btree')
    
    # Risk events indexes
    op.create_index('idx_risk_events_deployment', 'risk_events', ['deployment_id'], 
                    schema='strategies', postgresql_using='btree')
    op.create_index('idx_risk_events_type', 'risk_events', ['event_type'], 
                    schema='strategies', postgresql_using='btree')
    op.create_index('idx_risk_events_severity', 'risk_events', ['severity'], 
                    schema='strategies', postgresql_using='btree')
    op.create_index('idx_risk_events_resolved', 'risk_events', ['resolved'], 
                    schema='strategies', postgresql_using='btree')
    op.create_index('idx_risk_events_created', 'risk_events', ['created_at'], 
                    schema='strategies', postgresql_using='btree')
    
    # Create enhanced views
    
    # Strategy performance summary view
    op.execute("""
        CREATE OR REPLACE VIEW strategies.strategy_performance_summary AS
        SELECT 
            sd.strategy_id,
            sd.name as strategy_name,
            sd.version,
            COUNT(sb.backtest_id) as total_backtests,
            AVG(sb.total_return) as avg_return,
            AVG(sb.sharpe_ratio) as avg_sharpe,
            AVG(sb.max_drawdown) as avg_drawdown,
            MAX(sb.created_at) as last_backtest_date,
            COUNT(dep.deployment_id) as active_deployments,
            SUM(dep.allocated_capital) as total_allocated_capital
        FROM strategies.strategy_definitions sd
        LEFT JOIN strategies.strategy_backtests sb ON sd.strategy_id = sb.strategy_id
        LEFT JOIN strategies.strategy_deployments dep ON sd.strategy_id = dep.strategy_id AND dep.status = 'ACTIVE'
        WHERE sd.active = TRUE
        GROUP BY sd.strategy_id, sd.name, sd.version;
    """)
    
    # Live trading summary view
    op.execute("""
        CREATE OR REPLACE VIEW strategies.live_trading_summary AS
        SELECT 
            dep.deployment_id,
            dep.name as deployment_name,
            sd.name as strategy_name,
            dep.status,
            dep.allocated_capital,
            dep.current_capital,
            (dep.current_capital - dep.allocated_capital) as pnl,
            CASE 
                WHEN dep.allocated_capital > 0 
                THEN ((dep.current_capital - dep.allocated_capital) / dep.allocated_capital * 100)
                ELSE 0 
            END as pnl_pct,
            COUNT(pos.position_id) as active_positions,
            COALESCE(SUM(pos.position_value), 0) as total_position_value,
            COUNT(ord.order_id) as total_orders,
            COUNT(CASE WHEN ord.status = 'FILLED' THEN 1 END) as filled_orders,
            COUNT(CASE WHEN ord.status = 'PENDING' THEN 1 END) as pending_orders,
            dep.created_at as deployment_date,
            dep.updated_at as last_updated
        FROM strategies.strategy_deployments dep
        JOIN strategies.strategy_definitions sd ON dep.strategy_id = sd.strategy_id
        LEFT JOIN strategies.portfolio_positions pos ON dep.strategy_id = pos.strategy_id
        LEFT JOIN strategies.orders ord ON dep.deployment_id = ord.deployment_id
        GROUP BY dep.deployment_id, dep.name, sd.name, dep.status, 
                 dep.allocated_capital, dep.current_capital, dep.created_at, dep.updated_at;
    """)
    
    # Risk monitoring view
    op.execute("""
        CREATE OR REPLACE VIEW strategies.risk_monitoring_summary AS
        SELECT 
            dep.deployment_id,
            dep.name as deployment_name,
            sd.name as strategy_name,
            dep.status,
            dep.max_drawdown_limit,
            dep.daily_loss_limit,
            COUNT(re.event_id) as total_risk_events,
            COUNT(CASE WHEN re.severity = 'CRITICAL' THEN 1 END) as critical_events,
            COUNT(CASE WHEN re.severity = 'WARNING' THEN 1 END) as warning_events,
            COUNT(CASE WHEN re.resolved = FALSE THEN 1 END) as unresolved_events,
            MAX(re.created_at) as last_risk_event
        FROM strategies.strategy_deployments dep
        JOIN strategies.strategy_definitions sd ON dep.strategy_id = sd.strategy_id
        LEFT JOIN strategies.risk_events re ON dep.deployment_id = re.deployment_id
        GROUP BY dep.deployment_id, dep.name, sd.name, dep.status, 
                 dep.max_drawdown_limit, dep.daily_loss_limit;
    """)
    
    # Daily performance tracking view
    op.execute("""
        CREATE OR REPLACE VIEW strategies.daily_performance_tracking AS
        SELECT 
            pm.entity_type,
            pm.entity_id,
            CASE 
                WHEN pm.entity_type = 'DEPLOYMENT' THEN dep.name
                WHEN pm.entity_type = 'BACKTEST' THEN bt.name
            END as entity_name,
            sd.name as strategy_name,
            pm.metric_date,
            pm.daily_return,
            pm.cumulative_return,
            pm.portfolio_value,
            pm.sharpe_ratio,
            pm.max_drawdown,
            pm.total_trades,
            pm.win_rate,
            pm.profit_factor
        FROM strategies.performance_metrics pm
        LEFT JOIN strategies.strategy_deployments dep ON pm.entity_type = 'DEPLOYMENT' AND pm.entity_id = dep.deployment_id
        LEFT JOIN strategies.strategy_backtests bt ON pm.entity_type = 'BACKTEST' AND pm.entity_id = bt.backtest_id
        LEFT JOIN strategies.strategy_definitions sd ON 
            (pm.entity_type = 'DEPLOYMENT' AND dep.strategy_id = sd.strategy_id) OR
            (pm.entity_type = 'BACKTEST' AND bt.strategy_id = sd.strategy_id)
        ORDER BY pm.metric_date DESC, pm.entity_type, pm.entity_id;
    """)


def downgrade() -> None:
    """Remove enhanced views and indexes."""
    
    # Drop views
    op.execute("DROP VIEW IF EXISTS strategies.daily_performance_tracking")
    op.execute("DROP VIEW IF EXISTS strategies.risk_monitoring_summary")
    op.execute("DROP VIEW IF EXISTS strategies.live_trading_summary")
    op.execute("DROP VIEW IF EXISTS strategies.strategy_performance_summary")
    
    # Drop indexes
    op.drop_index('idx_risk_events_created', table_name='risk_events', schema='strategies')
    op.drop_index('idx_risk_events_resolved', table_name='risk_events', schema='strategies')
    op.drop_index('idx_risk_events_severity', table_name='risk_events', schema='strategies')
    op.drop_index('idx_risk_events_type', table_name='risk_events', schema='strategies')
    op.drop_index('idx_risk_events_deployment', table_name='risk_events', schema='strategies')
    
    op.drop_index('idx_performance_metrics_entity_date', table_name='performance_metrics', schema='strategies')
    op.drop_index('idx_performance_metrics_date', table_name='performance_metrics', schema='strategies')
    op.drop_index('idx_performance_metrics_entity', table_name='performance_metrics', schema='strategies')
    
    op.drop_index('idx_orders_ibkr_id', table_name='orders', schema='strategies')
    op.drop_index('idx_orders_created', table_name='orders', schema='strategies')
    op.drop_index('idx_orders_status', table_name='orders', schema='strategies')
    op.drop_index('idx_orders_symbol', table_name='orders', schema='strategies')
    op.drop_index('idx_orders_deployment', table_name='orders', schema='strategies')
    
    op.drop_index('idx_strategy_deployments_created', table_name='strategy_deployments', schema='strategies')
    op.drop_index('idx_strategy_deployments_status', table_name='strategy_deployments', schema='strategies')
    op.drop_index('idx_strategy_deployments_strategy', table_name='strategy_deployments', schema='strategies')
    
    op.drop_index('idx_portfolio_positions_updated', table_name='portfolio_positions', schema='strategies')
    op.drop_index('idx_portfolio_positions_symbol', table_name='portfolio_positions', schema='strategies')
    op.drop_index('idx_portfolio_positions_strategy', table_name='portfolio_positions', schema='strategies')
    
    op.drop_index('idx_strategy_signals_type', table_name='strategy_signals', schema='strategies')
    op.drop_index('idx_strategy_signals_symbol_time', table_name='strategy_signals', schema='strategies')
    op.drop_index('idx_strategy_signals_strategy_time', table_name='strategy_signals', schema='strategies')
