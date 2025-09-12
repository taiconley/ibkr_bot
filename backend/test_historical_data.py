#!/usr/bin/env python3
"""
Simple test script for Historical Data Service.

This script demonstrates fetching historical data and optionally storing it in the database.
"""

import asyncio
import sys
import os
from datetime import datetime, timedelta
from typing import List

# Add the backend directory to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from services.data.historical_data_service import historical_data_service
from services.core.cache_manager import cache_manager
from services.core.ibkr_client import ibkr_client
from api.v1.models.data_models import HistoricalBar


async def test_fetch_historical_bars(
    symbol: str = "AAPL",
    days_back: int = 5,
    bar_size: str = "1 day",
    data_type: str = "TRADES"
) -> List[HistoricalBar]:
    """
    Test fetching historical bars from the service.
    
    Args:
        symbol: Stock symbol to fetch
        days_back: Number of days back to fetch
        bar_size: Bar size
        data_type: Data type
        
    Returns:
        List of historical bars
    """
    print(f"🔍 Testing Historical Data Service")
    print(f"📊 Symbol: {symbol}")
    print(f"📅 Date Range: {days_back} days back")
    print(f"⏱️  Bar Size: {bar_size}")
    print(f"📈 Data Type: {data_type}")
    print("-" * 50)
    
    # Calculate date range
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days_back)
    
    try:
        # Initialize IBKR client
        print("🔧 Connecting to IBKR...")
        await ibkr_client.connect()
        
        print("✅ IBKR client connected successfully")
        print()
        
        # Fetch historical data using IBKR client directly (mock mode)
        print(f"📥 Fetching historical data from IBKR for {symbol}...")
        bars = await ibkr_client.get_historical_data(
            symbol=symbol,
            start_date=start_date,
            end_date=end_date,
            bar_size=bar_size,
            data_type=data_type
        )
        
        print(f"✅ Successfully fetched {len(bars)} bars")
        print()
        
        # Display the bars
        if bars:
            print("📊 Historical Bars:")
            print(f"{'Date':<12} {'Open':<8} {'High':<8} {'Low':<8} {'Close':<8} {'Volume':<10}")
            print("-" * 60)
            
            for i, bar in enumerate(bars[:5]):  # Show only first 5 bars
                date_str = bar.timestamp.strftime("%Y-%m-%d")
                print(f"{date_str:<12} {bar.open_price:<8} {bar.high_price:<8} {bar.low_price:<8} {bar.close_price:<8} {bar.volume:<10}")
                
                if i == 4:  # Stop after 5 bars
                    break
            
            if len(bars) > 5:
                print(f"... and {len(bars) - 5} more bars")
        else:
            print("⚠️  No bars found for the specified criteria")
        
        return bars
        
    except Exception as e:
        print(f"❌ Error fetching historical data: {e}")
        return []
    
    finally:
        # Cleanup
        await ibkr_client.disconnect()


async def test_store_historical_bars(bars: List[HistoricalBar], symbol: str = "AAPL") -> None:
    """
    Test storing historical bars in the database.
    
    Args:
        bars: List of historical bars to store
        symbol: Stock symbol
    """
    if not bars:
        print("⚠️  No bars to store")
        return
    
    print()
    print("💾 Testing Database Storage")
    print("-" * 50)
    
    try:
        # Store bars in database
        print(f"💾 Storing {len(bars)} bars for {symbol} in database...")
        
        stored_count = await historical_data_service.store_historical_data(
            symbol=symbol,
            bars=bars,
            bar_size="1 day",
            data_type="TRADES"
        )
        
        print(f"✅ Successfully stored {stored_count} bars in database")
        
        # Verify storage by fetching data range
        print("🔍 Verifying storage...")
        data_range = await historical_data_service.get_available_data_range(
            symbol=symbol,
            bar_size="1 day",
            data_type="TRADES"
        )
        
        if data_range:
            print(f"📊 Database now contains:")
            print(f"   • Symbol: {symbol}")
            print(f"   • Date Range: {data_range.start_date.strftime('%Y-%m-%d')} to {data_range.end_date.strftime('%Y-%m-%d')}")
            print(f"   • Total Bars: {data_range.bar_count}")
        else:
            print("⚠️  Could not verify data storage")
        
    except Exception as e:
        print(f"❌ Error storing historical data: {e}")


async def test_fetch_from_database(symbol: str = "AAPL") -> None:
    """
    Test fetching stored data from the database.
    
    Args:
        symbol: Stock symbol to fetch
    """
    print()
    print("🗄️  Testing Database Retrieval")
    print("-" * 50)
    
    try:
        # Calculate date range (last 10 days to ensure we get stored data)
        end_date = datetime.now()
        start_date = end_date - timedelta(days=10)
        
        print(f"📥 Fetching stored data for {symbol} from database...")
        
        # Fetch from database (force refresh disabled to use DB)
        bars = await historical_data_service.fetch_historical_bars(
            symbol=symbol,
            start_date=start_date,
            end_date=end_date,
            bar_size="1 day",
            data_type="TRADES",
            use_cache=False,  # Skip cache to test DB directly
            force_refresh=False
        )
        
        if bars:
            print(f"✅ Successfully retrieved {len(bars)} bars from database")
            print()
            print("📊 Stored Historical Bars:")
            print(f"{'Date':<12} {'Open':<8} {'High':<8} {'Low':<8} {'Close':<8} {'Volume':<10}")
            print("-" * 60)
            
            for bar in bars[:3]:  # Show first 3 bars
                date_str = bar.timestamp.strftime("%Y-%m-%d")
                print(f"{date_str:<12} {bar.open_price:<8} {bar.high_price:<8} {bar.low_price:<8} {bar.close_price:<8} {bar.volume:<10}")
        else:
            print("⚠️  No stored data found")
        
    except Exception as e:
        print(f"❌ Error fetching from database: {e}")


async def main():
    """Main test function."""
    print("🚀 IBKR Connection Test - Historical Data")
    print("=" * 50)
    
    # Test 1: Fetch historical bars from IBKR (mock mode)
    bars = await test_fetch_historical_bars(
        symbol="AAPL",
        days_back=5,
        bar_size="1 day",
        data_type="TRADES"
    )
    
    if bars:
        print("✅ IBKR connection test successful!")
        print(f"✅ Retrieved {len(bars)} historical bars")
    else:
        print("❌ IBKR connection test failed - no data retrieved")
    
    print()
    print("🎉 IBKR connection test completed!")
    print("=" * 50)


if __name__ == "__main__":
    # Run the test
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n⚠️  Test interrupted by user")
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
