#!/usr/bin/env python3
"""
Quick IBKR Connection Test

Simple test to check IBKR API connection without the full test suite.
"""

import asyncio
import sys
from pathlib import Path

# Add backend to path
backend_path = Path(__file__).parent / "backend"
sys.path.insert(0, str(backend_path))

from services.core.ibkr_client import ibkr_client


async def quick_test():
    """Quick connection test."""
    print("🔧 Quick IBKR Connection Test")
    print("=" * 40)
    
    # Check if we're in mock mode
    print(f"Mock mode: {ibkr_client.mock_mode}")
    
    if ibkr_client.mock_mode:
        print("✅ Running in mock mode - no TWS/Gateway needed")
        connected = await ibkr_client.connect()
        print(f"Connection result: {connected}")
        return
    
    print("🔌 Attempting real IBKR connection...")
    print("   This will timeout in 10 seconds if TWS/Gateway is not configured")
    
    try:
        # Try connection with short timeout
        connected = await asyncio.wait_for(ibkr_client.connect(), timeout=10)
        
        if connected:
            print("✅ SUCCESS: Connected to TWS/Gateway!")
            print(f"   Status: {ibkr_client.status.value}")
            
            # Try to disconnect
            await ibkr_client.disconnect()
            print("✅ Disconnected successfully")
        else:
            print("❌ FAILED: Could not connect")
            print(f"   Error: {ibkr_client.last_error}")
            
    except asyncio.TimeoutError:
        print("⏰ TIMEOUT: Connection took too long")
        print("   This usually means:")
        print("   1. TWS/Gateway is not running")
        print("   2. API is not enabled in TWS/Gateway")
        print("   3. Port 7497 is not accessible")
        print("   4. Trusted IP addresses not configured")
        
    except Exception as e:
        print(f"❌ ERROR: {e}")
    
    print("\n🛠️  If connection failed, check:")
    print("   • TWS/Gateway is running")
    print("   • API is enabled (File > Global Configuration > API > Settings)")
    print("   • Socket port is 7497 (paper) or 7496 (live)")
    print("   • Trusted IPs include 127.0.0.1 and 0.0.0.0")


if __name__ == "__main__":
    asyncio.run(quick_test())
