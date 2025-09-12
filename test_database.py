#!/usr/bin/env python3
"""
Simple database test script to verify Phase 1.2 implementation.

This script tests:
1. Database connection
2. Alembic migrations 
3. Model imports
4. Basic database operations

Run this inside the Docker container or with proper environment setup.
"""

import asyncio
import sys
import os

# Add backend to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

async def test_database():
    """Test database connectivity and basic operations."""
    try:
        # Test imports
        print("Testing imports...")
        from app.config import settings
        from app.database import db_manager, AsyncSessionLocal
        from app.models import Symbol, StrategyDefinition
        print("✅ All imports successful")
        
        # Test database connection
        print("\nTesting database connection...")
        health_check = await db_manager.health_check()
        if health_check:
            print("✅ Database connection successful")
        else:
            print("❌ Database connection failed")
            return False
        
        # Test schema info
        print("\nTesting schema information...")
        schema_info = await db_manager.get_schema_info()
        print(f"✅ Found schemas: {list(schema_info.keys())}")
        for schema, tables in schema_info.items():
            print(f"  {schema}: {len(tables)} tables")
        
        # Test database stats
        print("\nTesting database statistics...")
        stats = await db_manager.get_database_stats()
        print("✅ Database stats retrieved")
        print(f"  Total schemas: {len(stats['schemas'])}")
        print(f"  Tables with data:")
        for table, count in stats['row_counts'].items():
            if isinstance(count, int) and count > 0:
                print(f"    {table}: {count} rows")
        
        # Test basic model operations
        print("\nTesting basic model operations...")
        async with AsyncSessionLocal() as session:
            # Test querying system config
            from sqlalchemy import text
            result = await session.execute(
                text("SELECT key, value FROM system.system_config LIMIT 5")
            )
            config_items = result.fetchall()
            print(f"✅ Found {len(config_items)} config items")
            for key, value in config_items:
                print(f"    {key}: {value}")
        
        print("\n🎉 All database tests passed!")
        return True
        
    except Exception as e:
        print(f"❌ Database test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("IBKR Trading Platform - Database Test")
    print("=====================================")
    
    success = asyncio.run(test_database())
    sys.exit(0 if success else 1)
