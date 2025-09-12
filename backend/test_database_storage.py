#!/usr/bin/env python3
"""
Database storage test for Historical Data Service.

This script tests storing historical bars in the database and retrieving them.
"""

import asyncio
import sys
import os
from datetime import datetime, timedelta
from typing import List

# Add the backend directory to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from services.data.historical_data_service import historical_data_service
from services.core.ibkr_client import ibkr_client
from api.v1.models.data_models import HistoricalBar


async def test_database_storage():
    """Test storing and retrieving historical data from database."""
    
    print("🗄️  Database Storage Test")
    print("=" * 50)
    
    # Step 1: Get some test data from IBKR
    print("📥 Step 1: Fetching test data from IBKR...")
    
    try:
        await ibkr_client.connect()
        
        end_date = datetime.now()
        start_date = end_date - timedelta(days=3)
        
        bars = await ibkr_client.get_historical_data(
            symbol="TSLA",
            start_date=start_date,
            end_date=end_date,
            bar_size="1 day",
            data_type="TRADES"
        )
        
        print(f"✅ Retrieved {len(bars)} test bars from IBKR")
        
        if bars:
            print("📊 Sample data to store:")
            print(f"{'Date':<12} {'Open':<8} {'High':<8} {'Low':<8} {'Close':<8} {'Volume':<10}")
            print("-" * 60)
            for bar in bars[:3]:  # Show first 3
                date_str = bar.timestamp.strftime("%Y-%m-%d")
                print(f"{date_str:<12} {bar.open_price:<8} {bar.high_price:<8} {bar.low_price:<8} {bar.close_price:<8} {bar.volume:<10}")
        
        print()
        
        # Step 2: Store the data in database
        print("💾 Step 2: Storing data in database...")
        
        stored_count = await historical_data_service.store_historical_data(
            symbol="TSLA",
            bars=bars,
            bar_size="1 day",
            data_type="TRADES"
        )
        
        print(f"✅ Successfully stored {stored_count} bars in database")
        print()
        
        # Step 3: Retrieve data from database
        print("🔍 Step 3: Retrieving stored data from database...")
        
        # Get data range info
        data_range = await historical_data_service.get_available_data_range(
            symbol="TSLA",
            bar_size="1 day",
            data_type="TRADES"
        )
        
        if data_range:
            print(f"📊 Database contains:")
            print(f"   • Symbol: TSLA")
            print(f"   • Date Range: {data_range.start_date.strftime('%Y-%m-%d')} to {data_range.end_date.strftime('%Y-%m-%d')}")
            print(f"   • Total Bars: {data_range.bar_count}")
        
        # Fetch the actual data using the service
        retrieved_bars = await historical_data_service.fetch_historical_bars(
            symbol="TSLA",
            start_date=start_date,
            end_date=end_date,
            bar_size="1 day",
            data_type="TRADES",
            use_cache=False,  # Skip cache to test database directly
            force_refresh=False  # Don't force IBKR fetch, use database
        )
        
        print(f"✅ Retrieved {len(retrieved_bars)} bars from database")
        
        if retrieved_bars:
            print("📊 Retrieved data from database:")
            print(f"{'Date':<12} {'Open':<8} {'High':<8} {'Low':<8} {'Close':<8} {'Volume':<10}")
            print("-" * 60)
            for bar in retrieved_bars[:3]:  # Show first 3
                date_str = bar.timestamp.strftime("%Y-%m-%d")
                print(f"{date_str:<12} {bar.open_price:<8} {bar.high_price:<8} {bar.low_price:<8} {bar.close_price:<8} {bar.volume:<10}")
        
        print()
        
        # Step 4: Verify data integrity
        print("🔬 Step 4: Verifying data integrity...")
        
        if len(bars) == len(retrieved_bars):
            print("✅ Bar count matches")
        else:
            print(f"❌ Bar count mismatch: stored {len(bars)}, retrieved {len(retrieved_bars)}")
        
        # Compare a few data points
        if bars and retrieved_bars:
            original_bar = bars[0]
            retrieved_bar = retrieved_bars[0]
            
            if (original_bar.open_price == retrieved_bar.open_price and
                original_bar.close_price == retrieved_bar.close_price and
                original_bar.volume == retrieved_bar.volume):
                print("✅ Data integrity verified - prices and volume match")
            else:
                print("❌ Data integrity issue - values don't match")
                print(f"   Original: O={original_bar.open_price}, C={original_bar.close_price}, V={original_bar.volume}")
                print(f"   Retrieved: O={retrieved_bar.open_price}, C={retrieved_bar.close_price}, V={retrieved_bar.volume}")
        
        print()
        print("✅ Database storage test completed successfully!")
        
    except Exception as e:
        print(f"❌ Database storage test failed: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        await ibkr_client.disconnect()


async def main():
    """Main test function."""
    await test_database_storage()
    print("🎉 All database tests completed!")
    print("=" * 50)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n⚠️  Test interrupted by user")
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
