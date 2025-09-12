#!/usr/bin/env python3
"""
IBKR Integration Test Script

This script tests the complete IBKR integration including:
- Connection management
- Historical data fetching
- Real-time data subscriptions
- Account information retrieval
- Error handling and validation

Run this script with TWS or IB Gateway running on paper trading account.
"""

import asyncio
import sys
import os
from datetime import datetime, timedelta
from pathlib import Path

# Add backend to path
backend_path = Path(__file__).parent / "backend"
sys.path.insert(0, str(backend_path))

# Import services
from services.core.ibkr_client import ibkr_client
from services.core.ibkr_config import ibkr_config_manager
from services.core.ibkr_error_handler import ibkr_error_handler
from services.core.data_validator import data_validator
from services.data.historical_data_service import historical_data_service
from services.data.live_data_service import live_data_service
from services.trading.account_service import account_service


class IBKRIntegrationTester:
    """Comprehensive IBKR integration tester."""
    
    def __init__(self):
        self.test_results = {}
        self.test_symbols = ["AAPL", "GOOGL", "MSFT"]
        
    async def run_all_tests(self):
        """Run all integration tests."""
        print("🚀 Starting IBKR Integration Tests")
        print("=" * 50)
        
        # Test connection first (before configuration affects the client)
        await self.test_connection()
        
        # Test configuration
        await self.test_configuration()
        
        # Test historical data
        await self.test_historical_data()
        
        # Test account services
        await self.test_account_services()
        
        # Test live data (if connection successful)
        if self.test_results.get("connection", {}).get("success", False):
            await self.test_live_data()
        
        # Test error handling
        await self.test_error_handling()
        
        # Test data validation
        await self.test_data_validation()
        
        # Print summary
        self.print_test_summary()
        
        # Cleanup connection
        await self.cleanup_connection()
        
    async def test_configuration(self):
        """Test IBKR configuration management."""
        print("\n📋 Testing Configuration Management")
        print("-" * 30)
        
        try:
            # Load configuration
            config = ibkr_config_manager.load_config()
            print(f"✅ Configuration loaded successfully")
            print(f"   Host: {config.host}:{config.port}")
            print(f"   Environment: {config.environment.value}")
            print(f"   Client ID: {config.client_id}")
            
            # Test connection validation
            connection_test = await ibkr_config_manager.test_connection()
            print(f"   Connection test: {'✅ PASS' if connection_test['success'] else '❌ FAIL'}")
            if not connection_test['success']:
                print(f"   Error: {connection_test.get('error', 'Unknown')}")
            
            # Environment detection
            env = ibkr_config_manager.detect_environment()
            print(f"   Detected environment: {env.value}")
            
            self.test_results["configuration"] = {
                "success": True,
                "config_loaded": True,
                "connection_test": connection_test['success'],
                "environment": env.value
            }
            
        except Exception as e:
            print(f"❌ Configuration test failed: {e}")
            self.test_results["configuration"] = {"success": False, "error": str(e)}
    
    async def test_connection(self):
        """Test IBKR connection."""
        print("\n🔌 Testing IBKR Connection")
        print("-" * 30)
        
        # Check if we're in mock mode
        print(f"Mock mode: {ibkr_client.mock_mode}")
        
        if ibkr_client.mock_mode:
            print("✅ Running in mock mode - no TWS/Gateway needed")
            connected = await ibkr_client.connect()
            print(f"Connection result: {connected}")
            self.test_results["connection"] = {
                "success": True,
                "connected": connected,
                "mock_mode": True
            }
            return
        
        print("🔌 Attempting real IBKR connection...")
        print("   This will timeout in 10 seconds if TWS/Gateway is not configured")
        
        try:
            # Try connection with short timeout - same as quick test
            connected = await asyncio.wait_for(ibkr_client.connect(), timeout=10)
            
            if connected:
                print("✅ SUCCESS: Connected to TWS/Gateway!")
                print(f"   Status: {ibkr_client.status.value}")
                
                # Test health check
                healthy = await ibkr_client.health_check()
                print(f"   Health check: {'✅ HEALTHY' if healthy else '❌ UNHEALTHY'}")
                
                self.test_results["connection"] = {
                    "success": True,
                    "connected": connected,
                    "healthy": healthy,
                    "mock_mode": ibkr_client.mock_mode
                }
                
                # Keep connection alive for other tests
                print("✅ Keeping connection alive for other tests")
            else:
                print("❌ FAILED: Could not connect")
                print(f"   Error: {ibkr_client.last_error}")
                self.test_results["connection"] = {
                    "success": False,
                    "error": ibkr_client.last_error or "Connection failed"
                }
                
        except asyncio.TimeoutError:
            print("⏰ TIMEOUT: Connection took too long")
            print("   This usually means:")
            print("   1. TWS/Gateway is not running")
            print("   2. API is not enabled in TWS/Gateway")
            print("   3. Port 7497 is not accessible")
            print("   4. Trusted IP addresses not configured")
            self.test_results["connection"] = {"success": False, "error": "Connection timeout"}
        except Exception as e:
            print(f"❌ ERROR: {e}")
            self.test_results["connection"] = {"success": False, "error": str(e)}
    
    async def test_historical_data(self):
        """Test historical data fetching."""
        print("\n📊 Testing Historical Data")
        print("-" * 30)
        
        results = {}
        
        for symbol in self.test_symbols:
            try:
                print(f"   Testing {symbol}...")
                
                # Fetch recent data with timezone awareness
                from datetime import timezone
                end_date = datetime.now(timezone.utc)
                start_date = end_date - timedelta(days=30)
                
                bars = await historical_data_service.fetch_historical_bars(
                    symbol=symbol,
                    start_date=start_date,
                    end_date=end_date,
                    bar_size="1 day",
                    data_type="TRADES"
                )
                
                if bars:
                    print(f"     ✅ Retrieved {len(bars)} bars")
                    print(f"     📅 Date range: {bars[0].timestamp.date()} to {bars[-1].timestamp.date()}")
                    
                    # Test data validation
                    validation_result = data_validator.validate_historical_bars(bars)
                    print(f"     🔍 Validation: {'✅ PASS' if validation_result.is_valid else '⚠️  ISSUES'}")
                    
                    if validation_result.issues:
                        issue_counts = {}
                        for issue in validation_result.issues:
                            issue_counts[issue.severity.value] = issue_counts.get(issue.severity.value, 0) + 1
                        print(f"     📋 Issues: {dict(issue_counts)}")
                    
                    results[symbol] = {
                        "success": True,
                        "bars_count": len(bars),
                        "validation_passed": validation_result.is_valid,
                        "issues": len(validation_result.issues)
                    }
                else:
                    print(f"     ❌ No data retrieved")
                    results[symbol] = {"success": False, "error": "No data"}
                    
            except Exception as e:
                print(f"     ❌ Error: {e}")
                results[symbol] = {"success": False, "error": str(e)}
        
        self.test_results["historical_data"] = results
    
    async def test_account_services(self):
        """Test account services."""
        print("\n💰 Testing Account Services")
        print("-" * 30)
        
        try:
            # Test account summary
            print("   Testing account summary...")
            account_summary = await account_service.get_account_summary()
            
            if account_summary:
                print(f"     ✅ Account ID: {account_summary.account_id}")
                print(f"     💵 Net Liquidation: ${account_summary.net_liquidation:,.2f}")
                print(f"     💰 Available Funds: ${account_summary.available_funds:,.2f}")
                print(f"     📈 Buying Power: ${account_summary.buying_power:,.2f}")
            else:
                print("     ❌ No account data retrieved")
            
            # Test positions
            print("   Testing positions...")
            positions = await account_service.get_positions()
            print(f"     📊 Positions: {len(positions)}")
            
            for pos in positions[:3]:  # Show first 3 positions
                pnl = pos.unrealized_pnl or 0
                pnl_color = "🟢" if pnl >= 0 else "🔴"
                print(f"     {pnl_color} {pos.symbol}: {pos.quantity} shares @ ${pos.avg_cost:.2f} (P&L: ${pnl:.2f})")
            
            # Test portfolio value
            print("   Testing portfolio value...")
            portfolio = await account_service.get_portfolio_value()
            
            if portfolio:
                print(f"     💼 Total Value: ${portfolio.get('total_value', 0):,.2f}")
                print(f"     💵 Cash Value: ${portfolio.get('cash_value', 0):,.2f}")
                print(f"     📊 Position Count: {portfolio.get('position_count', 0)}")
            
            self.test_results["account_services"] = {
                "success": True,
                "account_summary": account_summary is not None,
                "positions_count": len(positions),
                "portfolio_data": portfolio is not None
            }
            
        except Exception as e:
            print(f"❌ Account services test failed: {e}")
            self.test_results["account_services"] = {"success": False, "error": str(e)}
    
    async def test_live_data(self):
        """Test live data subscriptions."""
        print("\n📡 Testing Live Data")
        print("-" * 30)
        
        results = {}
        
        # Start live data service
        await live_data_service.start()
        
        for symbol in self.test_symbols[:2]:  # Test first 2 symbols
            try:
                print(f"   Testing {symbol}...")
                
                # Subscribe to quotes
                subscription_id = await live_data_service.subscribe_to_symbol(
                    symbol=symbol,
                    callback=self._quote_callback
                )
                
                print(f"     ✅ Subscribed (ID: {subscription_id})")
                
                # Wait a bit for data
                await asyncio.sleep(2)
                
                # Get current quote
                quote = await live_data_service.get_current_quote(symbol)
                if quote:
                    print(f"     📊 Quote: Bid=${quote.bid or 'N/A'} Ask=${quote.ask or 'N/A'} Last=${quote.last or 'N/A'}")
                else:
                    print(f"     ⚠️  No quote data available")
                
                # Unsubscribe
                await live_data_service.unsubscribe(subscription_id)
                print(f"     ✅ Unsubscribed")
                
                results[symbol] = {
                    "success": True,
                    "subscribed": True,
                    "quote_available": quote is not None
                }
                
            except Exception as e:
                print(f"     ❌ Error: {e}")
                results[symbol] = {"success": False, "error": str(e)}
        
        # Stop live data service
        await live_data_service.stop()
        
        self.test_results["live_data"] = results
    
    async def test_error_handling(self):
        """Test error handling system."""
        print("\n⚠️  Testing Error Handling")
        print("-" * 30)
        
        try:
            # Get error handler stats
            stats = ibkr_error_handler.get_error_stats()
            print(f"   📊 Total errors handled: {stats['total_errors']}")
            print(f"   🔄 Successful retries: {stats['successful_retries']}")
            print(f"   ❌ Failed retries: {stats['failed_retries']}")
            print(f"   🔌 Circuit breaker trips: {stats['circuit_breaker_trips']}")
            
            # Test error classification
            test_error = ibkr_error_handler.classify_error(502, "Couldn't connect to TWS")
            print(f"   🏷️  Error 502 classified as: {test_error.category.value} ({test_error.severity.value})")
            print(f"   🔄 Retryable: {test_error.is_retryable}")
            
            self.test_results["error_handling"] = {
                "success": True,
                "stats": stats,
                "classification_working": True
            }
            
        except Exception as e:
            print(f"❌ Error handling test failed: {e}")
            self.test_results["error_handling"] = {"success": False, "error": str(e)}
    
    async def test_data_validation(self):
        """Test data validation system."""
        print("\n🔍 Testing Data Validation")
        print("-" * 30)
        
        try:
            # Get validation stats
            stats = data_validator.get_validation_stats()
            print(f"   📊 Total validations: {stats['total_validations']}")
            print(f"   ✅ Validation rate: {stats['validation_rate']:.2%}")
            print(f"   🔧 Correction rate: {stats['correction_rate']:.2%}")
            
            # Test quote validation
            test_quote = {
                "symbol": "AAPL",
                "bid": 150.25,
                "ask": 150.30,
                "last": 150.28,
                "volume": 1000000
            }
            
            validation_result = data_validator.validate_quote_data(test_quote)
            print(f"   🧪 Test quote validation: {'✅ PASS' if validation_result.is_valid else '❌ FAIL'}")
            
            self.test_results["data_validation"] = {
                "success": True,
                "stats": stats,
                "quote_validation": validation_result.is_valid
            }
            
        except Exception as e:
            print(f"❌ Data validation test failed: {e}")
            self.test_results["data_validation"] = {"success": False, "error": str(e)}
    
    def _quote_callback(self, symbol: str, data: dict):
        """Callback for live data updates."""
        # This would normally process the live data
        pass
    
    async def cleanup_connection(self):
        """Clean up IBKR connection at the end of tests."""
        try:
            if ibkr_client.status.value != "disconnected":
                print("\n🧹 Cleaning up IBKR connection...")
                await ibkr_client.disconnect()
                print("✅ Connection closed successfully")
        except Exception as e:
            print(f"⚠️  Error during cleanup: {e}")
    
    def print_test_summary(self):
        """Print comprehensive test summary."""
        print("\n" + "=" * 50)
        print("📋 TEST SUMMARY")
        print("=" * 50)
        
        total_tests = len(self.test_results)
        passed_tests = len([r for r in self.test_results.values() if r.get("success", False)])
        
        print(f"Overall: {passed_tests}/{total_tests} tests passed ({passed_tests/total_tests*100:.1f}%)")
        print()
        
        for test_name, result in self.test_results.items():
            status = "✅ PASS" if result.get("success", False) else "❌ FAIL"
            print(f"{test_name.replace('_', ' ').title()}: {status}")
            
            if not result.get("success", False) and "error" in result:
                print(f"   Error: {result['error']}")
        
        print("\n" + "=" * 50)
        
        # Recommendations
        print("🔧 RECOMMENDATIONS:")
        
        if not self.test_results.get("connection", {}).get("success", False):
            print("   • Ensure TWS or IB Gateway is running")
            print("   • Check API settings in TWS/Gateway")
            print("   • Verify host/port configuration")
        
        if self.test_results.get("connection", {}).get("mock_mode", False):
            print("   • Install ibapi package for real IBKR integration: pip install ibapi")
        
        historical_success = all(
            r.get("success", False) 
            for r in self.test_results.get("historical_data", {}).values()
        )
        if not historical_success:
            print("   • Check market data subscriptions")
            print("   • Verify symbol validity")
        
        print()


async def main():
    """Main test runner."""
    print("🔧 IBKR Integration Test Suite")
    print("Make sure TWS or IB Gateway is running before starting tests!")
    print()
    
    # Wait for user confirmation
    try:
        input("Press Enter to start tests (Ctrl+C to cancel)...")
    except KeyboardInterrupt:
        print("\nTests cancelled.")
        return
    
    tester = IBKRIntegrationTester()
    await tester.run_all_tests()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nTests interrupted by user.")
    except Exception as e:
        print(f"\nUnexpected error: {e}")
        sys.exit(1)
