"""
Database connection and ORM models for the IBKR Trading Platform.

This module provides SQLAlchemy async engine setup, session management,
and base model definitions.
"""

from sqlalchemy import create_engine, MetaData, text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import sessionmaker
import logging
from typing import AsyncGenerator, List, Dict, Any

from app.config import settings

# Import all models to ensure they're registered
from app.models.base import Base
from app.models import *

logger = logging.getLogger(__name__)

# Create async engine
async_engine = create_async_engine(
    settings.database_url,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_pre_ping=True,
    echo=settings.DEBUG
)

# Create async session factory
AsyncSessionLocal = async_sessionmaker(
    async_engine,
    class_=AsyncSession,
    expire_on_commit=False
)

# Create sync engine for migrations and admin tasks
sync_engine = create_engine(
    settings.database_url.replace("+asyncpg", ""),
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_pre_ping=True,
    echo=settings.DEBUG
)

# Create sync session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=sync_engine)

# Metadata for schema reflection
metadata = MetaData()


async def init_db():
    """Initialize database connection and create tables if needed."""
    try:
        # Test connection
        async with async_engine.begin() as conn:
            await conn.run_sync(lambda _: logger.info("Database connection established"))
        
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise


async def close_db():
    """Close database connections."""
    try:
        await async_engine.dispose()
        logger.info("Database connections closed")
    except Exception as e:
        logger.error(f"Error closing database connections: {e}")


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency to get database session.
    
    Yields:
        AsyncSession: Database session
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


def get_sync_db():
    """
    Get synchronous database session for migrations and admin tasks.
    
    Returns:
        Session: Synchronous database session
    """
    db = SessionLocal()
    try:
        return db
    finally:
        db.close()


class DatabaseManager:
    """Database manager for advanced operations."""
    
    def __init__(self):
        self.async_engine = async_engine
        self.sync_engine = sync_engine
    
    async def execute_query(self, query: str, params: dict = None):
        """Execute a raw SQL query asynchronously."""
        async with AsyncSessionLocal() as session:
            result = await session.execute(text(query), params or {})
            await session.commit()
            return result
    
    async def health_check(self) -> bool:
        """Check database health."""
        try:
            async with AsyncSessionLocal() as session:
                await session.execute(text("SELECT 1"))
                return True
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return False
    
    async def get_table_info(self, table_name: str, schema: str = None):
        """Get information about a specific table."""
        async with AsyncSessionLocal() as session:
            query = """
            SELECT column_name, data_type, is_nullable, column_default
            FROM information_schema.columns
            WHERE table_name = :table_name
            """
            params = {"table_name": table_name}
            
            if schema:
                query += " AND table_schema = :schema"
                params["schema"] = schema
            
            query += " ORDER BY ordinal_position;"
            
            result = await session.execute(text(query), params)
            return result.fetchall()
    
    async def get_schema_info(self) -> Dict[str, List[str]]:
        """Get information about all schemas and their tables."""
        async with AsyncSessionLocal() as session:
            query = """
            SELECT table_schema, table_name
            FROM information_schema.tables
            WHERE table_schema IN ('market_data', 'strategies', 'system')
            ORDER BY table_schema, table_name;
            """
            result = await session.execute(text(query))
            
            schema_info = {}
            for row in result.fetchall():
                schema, table = row
                if schema not in schema_info:
                    schema_info[schema] = []
                schema_info[schema].append(table)
            
            return schema_info
    
    async def get_table_row_count(self, table_name: str, schema: str = None) -> int:
        """Get row count for a specific table."""
        async with AsyncSessionLocal() as session:
            full_table_name = f"{schema}.{table_name}" if schema else table_name
            query = f"SELECT COUNT(*) FROM {full_table_name}"
            result = await session.execute(text(query))
            return result.scalar()
    
    async def get_database_stats(self) -> Dict[str, Any]:
        """Get comprehensive database statistics."""
        stats = {}
        
        # Get schema info
        stats["schemas"] = await self.get_schema_info()
        
        # Get row counts for key tables
        stats["row_counts"] = {}
        key_tables = [
            ("market_data", "symbols"),
            ("market_data", "real_time_ticks"),
            ("market_data", "real_time_quotes"),
            ("market_data", "historical_bars"),
            ("market_data", "daily_bars"),
            ("strategies", "strategy_definitions"),
            ("strategies", "strategy_backtests"),
            ("strategies", "strategy_trades"),
            ("strategies", "strategy_signals"),
            ("strategies", "portfolio_positions"),
            ("strategies", "strategy_deployments"),
            ("strategies", "orders"),
            ("strategies", "performance_metrics"),
            ("strategies", "risk_events"),
            ("system", "data_ingestion_log"),
            ("system", "system_config"),
        ]
        
        for schema, table in key_tables:
            try:
                count = await self.get_table_row_count(table, schema)
                stats["row_counts"][f"{schema}.{table}"] = count
            except Exception as e:
                logger.warning(f"Could not get row count for {schema}.{table}: {e}")
                stats["row_counts"][f"{schema}.{table}"] = "N/A"
        
        return stats
    
    async def cleanup_old_data(self, retention_days: int = None) -> Dict[str, int]:
        """Clean up old data based on retention policy."""
        if retention_days is None:
            # Get retention days from system config
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    text("SELECT value FROM system.system_config WHERE key = 'data_retention_days'")
                )
                row = result.fetchone()
                retention_days = int(row[0]) if row else 365
        
        cleanup_results = {}
        
        # Clean up old real-time ticks
        async with AsyncSessionLocal() as session:
            query = """
            DELETE FROM market_data.real_time_ticks 
            WHERE timestamp_utc < CURRENT_TIMESTAMP - INTERVAL '%s days'
            """
            result = await session.execute(text(query), (retention_days,))
            cleanup_results["real_time_ticks"] = result.rowcount
            
            # Clean up old real-time quotes
            query = """
            DELETE FROM market_data.real_time_quotes 
            WHERE timestamp_utc < CURRENT_TIMESTAMP - INTERVAL '%s days'
            """
            result = await session.execute(text(query), (retention_days,))
            cleanup_results["real_time_quotes"] = result.rowcount
            
            await session.commit()
        
        return cleanup_results


# Global database manager instance
db_manager = DatabaseManager()
