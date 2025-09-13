#!/usr/bin/env python3
"""
Docker Integration Test Suite for IBKR Trading Platform.

This script tests the live Docker Compose environment to verify all
Data Management APIs are working correctly with the actual services.
"""

import asyncio
import json
import sys
import time
from datetime import datetime, timedelta
from typing import Dict, List, Any
import aiohttp
import websockets
from urllib.parse import urlparse


class DockerIntegrationTester:
    """Integration tester for Docker Compose environment."""
    
    def __init__(self, base_url: str = "http://localhost:8082"):
        self.base_url = base_url
        self.session = None
        self.test_results = {}
        self.auth_token = None
        
    async def __aenter__(self):
        """Async context manager entry."""
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self.session:
            await self.session.close()
    
    async def authenticate(self):
        """Get authentication token."""
        try:
            # Try to get a token (using existing auth system)
            auth_data = {
                "username": "admin",  # Default admin user
                "password": "admin123"
            }
            
            async with self.session.post(f"{self.base_url}/api/v1/auth/login", json=auth_data) as response:
                if response.status == 200:
                    data = await response.json()
                    self.auth_token = data.get("access_token")
                    print("✅ Authentication successful")
                    return True
                else:
                    print("⚠️  Authentication failed, proceeding without token")
                    return False
        except Exception as e:
            print(f"⚠️  Authentication error: {e}, proceeding without token")
            return False
    
    @property
    def headers(self):
        """Get headers with authentication."""
        headers = {"Content-Type": "application/json"}
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"
        return headers
    
    async def test_system_health(self):
        """Test system health endpoints."""
        print("\n🏥 Testing System Health")
        print("-" * 40)
        
        endpoints = [
            ("/health", "Main health check"),
            ("/api/v1/system/health", "System health check"),
            ("/api/v1/data/health", "Data service health"),
            ("/api/v1/account/health", "Account service health")
        ]
        
        results = {}
        for endpoint, description in endpoints:
            try:
                async with self.session.get(f"{self.base_url}{endpoint}") as response:
                    status = response.status
                    data = await response.json()
                    
                    if status == 200:
                        print(f"  ✅ {description}: Healthy")
                        results[endpoint] = {"status": "healthy", "data": data}
                    else:
                        print(f"  ⚠️  {description}: Status {status}")
                        results[endpoint] = {"status": "unhealthy", "code": status}
                        
            except Exception as e:
                print(f"  ❌ {description}: Error - {e}")
                results[endpoint] = {"status": "error", "error": str(e)}
        
        self.test_results["system_health"] = results
        return results
    
    async def test_historical_data_endpoints(self):
        """Test historical data endpoints."""
        print("\n📊 Testing Historical Data Endpoints")
        print("-" * 40)
        
        results = {}
        
        # Test 1: Get historical data for a single symbol
        try:
            payload = {
                "symbol": "AAPL",
                "start_date": (datetime.now() - timedelta(days=30)).isoformat(),
                "end_date": datetime.now().isoformat(),
                "bar_size": "1 day",
                "data_type": "TRADES"
            }
            
            async with self.session.post(
                f"{self.base_url}/api/v1/data/historical",
                json=payload,
                headers=self.headers
            ) as response:
                status = response.status
                data = await response.json()
                
                if status == 200:
                    bars_count = data.get("total_bars", 0)
                    print(f"  ✅ Single symbol historical data: {bars_count} bars retrieved")
                    results["single_symbol"] = {"status": "success", "bars": bars_count}
                else:
                    print(f"  ❌ Single symbol historical data failed: {status}")
                    results["single_symbol"] = {"status": "failed", "code": status, "error": data}
                    
        except Exception as e:
            print(f"  ❌ Single symbol historical data error: {e}")
            results["single_symbol"] = {"status": "error", "error": str(e)}
        
        # Test 2: Bulk historical data
        try:
            payload = {
                "symbols": ["AAPL", "GOOGL", "MSFT"],
                "start_date": (datetime.now() - timedelta(days=7)).isoformat(),
                "end_date": datetime.now().isoformat(),
                "bar_size": "1 day",
                "data_type": "TRADES",
                "max_concurrent": 3
            }
            
            async with self.session.post(
                f"{self.base_url}/api/v1/data/historical/bulk",
                json=payload,
                headers=self.headers
            ) as response:
                status = response.status
                data = await response.json()
                
                if status == 200:
                    successful = len(data.get("successful_symbols", []))
                    failed = len(data.get("failed_symbols", []))
                    total_bars = data.get("total_bars", 0)
                    print(f"  ✅ Bulk historical data: {successful} successful, {failed} failed, {total_bars} total bars")
                    results["bulk_data"] = {
                        "status": "success", 
                        "successful": successful, 
                        "failed": failed,
                        "total_bars": total_bars
                    }
                else:
                    print(f"  ❌ Bulk historical data failed: {status}")
                    results["bulk_data"] = {"status": "failed", "code": status}
                    
        except Exception as e:
            print(f"  ❌ Bulk historical data error: {e}")
            results["bulk_data"] = {"status": "error", "error": str(e)}
        
        # Test 3: Data range information
        try:
            payload = {
                "symbol": "AAPL",
                "bar_size": "1 day",
                "data_type": "TRADES"
            }
            
            async with self.session.post(
                f"{self.base_url}/api/v1/data/range",
                json=payload,
                headers=self.headers
            ) as response:
                status = response.status
                data = await response.json()
                
                if status == 200:
                    total_bars = data.get("total_bars", 0)
                    print(f"  ✅ Data range info: {total_bars} bars available")
                    results["data_range"] = {"status": "success", "total_bars": total_bars}
                else:
                    print(f"  ❌ Data range info failed: {status}")
                    results["data_range"] = {"status": "failed", "code": status}
                    
        except Exception as e:
            print(f"  ❌ Data range info error: {e}")
            results["data_range"] = {"status": "error", "error": str(e)}
        
        self.test_results["historical_data"] = results
        return results
    
    async def test_live_data_endpoints(self):
        """Test live data endpoints."""
        print("\n📡 Testing Live Data Endpoints")
        print("-" * 40)
        
        results = {}
        
        # Test 1: Subscribe to live data
        try:
            payload = {
                "symbols": ["AAPL", "GOOGL"],
                "data_types": ["quotes"]
            }
            
            async with self.session.post(
                f"{self.base_url}/api/v1/data/subscribe",
                json=payload,
                headers=self.headers
            ) as response:
                status = response.status
                data = await response.json()
                
                if status == 200:
                    subscription_id = data.get("subscription_id")
                    subscribed = len(data.get("subscribed_symbols", []))
                    print(f"  ✅ Live data subscription: {subscribed} symbols subscribed")
                    results["subscribe"] = {
                        "status": "success", 
                        "subscription_id": subscription_id,
                        "subscribed_count": subscribed
                    }
                else:
                    print(f"  ❌ Live data subscription failed: {status}")
                    results["subscribe"] = {"status": "failed", "code": status}
                    
        except Exception as e:
            print(f"  ❌ Live data subscription error: {e}")
            results["subscribe"] = {"status": "error", "error": str(e)}
        
        # Test 2: Get active subscriptions
        try:
            async with self.session.get(
                f"{self.base_url}/api/v1/data/live/subscriptions",
                headers=self.headers
            ) as response:
                status = response.status
                data = await response.json()
                
                if status == 200:
                    subscription_count = len(data)
                    print(f"  ✅ Active subscriptions: {subscription_count} found")
                    results["active_subscriptions"] = {"status": "success", "count": subscription_count}
                else:
                    print(f"  ❌ Active subscriptions failed: {status}")
                    results["active_subscriptions"] = {"status": "failed", "code": status}
                    
        except Exception as e:
            print(f"  ❌ Active subscriptions error: {e}")
            results["active_subscriptions"] = {"status": "error", "error": str(e)}
        
        # Test 3: Get current quote
        try:
            async with self.session.get(
                f"{self.base_url}/api/v1/data/live/quote/AAPL",
                headers=self.headers
            ) as response:
                status = response.status
                
                if status == 200:
                    data = await response.json()
                    symbol = data.get("symbol")
                    print(f"  ✅ Current quote: {symbol} data retrieved")
                    results["current_quote"] = {"status": "success", "symbol": symbol}
                elif status == 404:
                    print(f"  ⚠️  Current quote: No data available (expected in mock mode)")
                    results["current_quote"] = {"status": "no_data", "code": status}
                else:
                    print(f"  ❌ Current quote failed: {status}")
                    results["current_quote"] = {"status": "failed", "code": status}
                    
        except Exception as e:
            print(f"  ❌ Current quote error: {e}")
            results["current_quote"] = {"status": "error", "error": str(e)}
        
        self.test_results["live_data"] = results
        return results
    
    async def test_account_endpoints(self):
        """Test account management endpoints."""
        print("\n💰 Testing Account Management Endpoints")
        print("-" * 40)
        
        results = {}
        
        # Test 1: Account summary
        try:
            async with self.session.get(
                f"{self.base_url}/api/v1/account/summary",
                headers=self.headers
            ) as response:
                status = response.status
                
                if status == 200:
                    data = await response.json()
                    account_id = data.get("account_id")
                    net_liquidation = data.get("net_liquidation")
                    print(f"  ✅ Account summary: {account_id}, Net: ${net_liquidation}")
                    results["summary"] = {"status": "success", "account_id": account_id}
                else:
                    print(f"  ❌ Account summary failed: {status}")
                    results["summary"] = {"status": "failed", "code": status}
                    
        except Exception as e:
            print(f"  ❌ Account summary error: {e}")
            results["summary"] = {"status": "error", "error": str(e)}
        
        # Test 2: Positions
        try:
            async with self.session.get(
                f"{self.base_url}/api/v1/account/positions",
                headers=self.headers
            ) as response:
                status = response.status
                
                if status == 200:
                    data = await response.json()
                    position_count = len(data)
                    print(f"  ✅ Positions: {position_count} positions found")
                    results["positions"] = {"status": "success", "count": position_count}
                else:
                    print(f"  ❌ Positions failed: {status}")
                    results["positions"] = {"status": "failed", "code": status}
                    
        except Exception as e:
            print(f"  ❌ Positions error: {e}")
            results["positions"] = {"status": "error", "error": str(e)}
        
        # Test 3: Orders
        try:
            async with self.session.get(
                f"{self.base_url}/api/v1/account/orders",
                headers=self.headers
            ) as response:
                status = response.status
                
                if status == 200:
                    data = await response.json()
                    order_count = len(data)
                    print(f"  ✅ Orders: {order_count} orders found")
                    results["orders"] = {"status": "success", "count": order_count}
                else:
                    print(f"  ❌ Orders failed: {status}")
                    results["orders"] = {"status": "failed", "code": status}
                    
        except Exception as e:
            print(f"  ❌ Orders error: {e}")
            results["orders"] = {"status": "error", "error": str(e)}
        
        # Test 4: Portfolio value
        try:
            async with self.session.get(
                f"{self.base_url}/api/v1/account/portfolio-value",
                headers=self.headers
            ) as response:
                status = response.status
                
                if status == 200:
                    data = await response.json()
                    total_value = data.get("total_value")
                    position_count = data.get("position_count")
                    print(f"  ✅ Portfolio value: ${total_value}, {position_count} positions")
                    results["portfolio_value"] = {"status": "success", "total_value": total_value}
                else:
                    print(f"  ❌ Portfolio value failed: {status}")
                    results["portfolio_value"] = {"status": "failed", "code": status}
                    
        except Exception as e:
            print(f"  ❌ Portfolio value error: {e}")
            results["portfolio_value"] = {"status": "error", "error": str(e)}
        
        self.test_results["account_endpoints"] = results
        return results
    
    async def test_symbol_management_endpoints(self):
        """Test symbol management endpoints."""
        print("\n🔤 Testing Symbol Management Endpoints")
        print("-" * 40)
        
        results = {}
        
        # Test 1: Get available symbols
        try:
            params = {"limit": 10, "offset": 0}
            async with self.session.get(
                f"{self.base_url}/api/v1/data/symbols",
                params=params,
                headers=self.headers
            ) as response:
                status = response.status
                
                if status == 200:
                    data = await response.json()
                    symbol_count = len(data)
                    print(f"  ✅ Available symbols: {symbol_count} symbols found")
                    results["get_symbols"] = {"status": "success", "count": symbol_count}
                else:
                    print(f"  ❌ Available symbols failed: {status}")
                    results["get_symbols"] = {"status": "failed", "code": status}
                    
        except Exception as e:
            print(f"  ❌ Available symbols error: {e}")
            results["get_symbols"] = {"status": "error", "error": str(e)}
        
        # Test 2: Add a new symbol
        try:
            payload = {
                "symbol": "TEST",
                "exchange": "SMART",
                "currency": "USD",
                "security_type": "STK"
            }
            
            async with self.session.post(
                f"{self.base_url}/api/v1/data/symbols",
                json=payload,
                headers=self.headers
            ) as response:
                status = response.status
                data = await response.json()
                
                if status == 200:
                    print(f"  ✅ Add symbol: TEST symbol added successfully")
                    results["add_symbol"] = {"status": "success"}
                elif status == 409:
                    print(f"  ⚠️  Add symbol: TEST symbol already exists (expected)")
                    results["add_symbol"] = {"status": "exists"}
                else:
                    print(f"  ❌ Add symbol failed: {status}")
                    results["add_symbol"] = {"status": "failed", "code": status}
                    
        except Exception as e:
            print(f"  ❌ Add symbol error: {e}")
            results["add_symbol"] = {"status": "error", "error": str(e)}
        
        self.test_results["symbol_management"] = results
        return results
    
    async def test_websocket_endpoints(self):
        """Test WebSocket endpoints."""
        print("\n🔌 Testing WebSocket Endpoints")
        print("-" * 40)
        
        results = {}
        
        # Convert HTTP URL to WebSocket URL
        ws_url = self.base_url.replace("http://", "ws://").replace("https://", "wss://")
        
        # Test 1: Live data WebSocket
        try:
            uri = f"{ws_url}/ws/live-data/test_connection_1"
            
            async with websockets.connect(uri, timeout=10) as websocket:
                # Wait for welcome message
                welcome_msg = await asyncio.wait_for(websocket.recv(), timeout=5)
                welcome_data = json.loads(welcome_msg)
                
                if welcome_data.get("type") == "connection_established":
                    print(f"  ✅ Live data WebSocket: Connection established")
                    
                    # Send ping
                    await websocket.send(json.dumps({"type": "ping"}))
                    pong_msg = await asyncio.wait_for(websocket.recv(), timeout=5)
                    pong_data = json.loads(pong_msg)
                    
                    if pong_data.get("type") == "pong":
                        print(f"  ✅ Live data WebSocket: Ping-pong successful")
                        results["live_data_ws"] = {"status": "success"}
                    else:
                        print(f"  ⚠️  Live data WebSocket: Unexpected pong response")
                        results["live_data_ws"] = {"status": "partial"}
                else:
                    print(f"  ⚠️  Live data WebSocket: Unexpected welcome message")
                    results["live_data_ws"] = {"status": "partial"}
                    
        except asyncio.TimeoutError:
            print(f"  ⚠️  Live data WebSocket: Connection timeout (may be normal)")
            results["live_data_ws"] = {"status": "timeout"}
        except Exception as e:
            print(f"  ❌ Live data WebSocket error: {e}")
            results["live_data_ws"] = {"status": "error", "error": str(e)}
        
        # Test 2: Account updates WebSocket
        try:
            uri = f"{ws_url}/ws/account-updates/test_connection_2"
            
            async with websockets.connect(uri, timeout=10) as websocket:
                welcome_msg = await asyncio.wait_for(websocket.recv(), timeout=5)
                welcome_data = json.loads(welcome_msg)
                
                if welcome_data.get("type") == "account_connection_established":
                    print(f"  ✅ Account updates WebSocket: Connection established")
                    results["account_ws"] = {"status": "success"}
                else:
                    print(f"  ⚠️  Account updates WebSocket: Unexpected welcome message")
                    results["account_ws"] = {"status": "partial"}
                    
        except asyncio.TimeoutError:
            print(f"  ⚠️  Account updates WebSocket: Connection timeout (may be normal)")
            results["account_ws"] = {"status": "timeout"}
        except Exception as e:
            print(f"  ❌ Account updates WebSocket error: {e}")
            results["account_ws"] = {"status": "error", "error": str(e)}
        
        self.test_results["websocket_endpoints"] = results
        return results
    
    async def test_api_documentation(self):
        """Test API documentation endpoints."""
        print("\n📚 Testing API Documentation")
        print("-" * 40)
        
        results = {}
        
        doc_endpoints = [
            ("/docs", "Swagger UI"),
            ("/redoc", "ReDoc"),
            ("/openapi.json", "OpenAPI spec"),
            ("/api", "API info")
        ]
        
        for endpoint, description in doc_endpoints:
            try:
                async with self.session.get(f"{self.base_url}{endpoint}") as response:
                    status = response.status
                    
                    if status == 200:
                        print(f"  ✅ {description}: Available")
                        results[endpoint] = {"status": "success"}
                    else:
                        print(f"  ❌ {description}: Status {status}")
                        results[endpoint] = {"status": "failed", "code": status}
                        
            except Exception as e:
                print(f"  ❌ {description} error: {e}")
                results[endpoint] = {"status": "error", "error": str(e)}
        
        self.test_results["api_documentation"] = results
        return results
    
    async def run_all_tests(self):
        """Run all integration tests."""
        print("🐳 Docker Integration Test Suite")
        print("=" * 50)
        print(f"Testing environment: {self.base_url}")
        
        # Authenticate first
        await self.authenticate()
        
        # Run all test suites
        await self.test_system_health()
        await self.test_historical_data_endpoints()
        await self.test_live_data_endpoints()
        await self.test_account_endpoints()
        await self.test_symbol_management_endpoints()
        await self.test_websocket_endpoints()
        await self.test_api_documentation()
        
        # Print summary
        self.print_test_summary()
    
    def print_test_summary(self):
        """Print comprehensive test summary."""
        print("\n" + "=" * 50)
        print("📋 INTEGRATION TEST SUMMARY")
        print("=" * 50)
        
        total_tests = 0
        passed_tests = 0
        
        for category, tests in self.test_results.items():
            print(f"\n📁 {category.replace('_', ' ').title()}:")
            
            for test_name, result in tests.items():
                total_tests += 1
                status = result.get("status", "unknown")
                
                if status == "success":
                    print(f"  ✅ {test_name}: PASS")
                    passed_tests += 1
                elif status in ["partial", "timeout", "no_data", "exists"]:
                    print(f"  ⚠️  {test_name}: PARTIAL ({status})")
                    passed_tests += 0.5  # Partial credit
                elif status == "failed":
                    code = result.get("code", "unknown")
                    print(f"  ❌ {test_name}: FAIL (HTTP {code})")
                elif status == "error":
                    error = result.get("error", "unknown")
                    print(f"  ❌ {test_name}: ERROR ({error})")
                else:
                    print(f"  ❓ {test_name}: UNKNOWN ({status})")
        
        # Overall results
        success_rate = (passed_tests / total_tests * 100) if total_tests > 0 else 0
        print(f"\n🎯 Overall Results: {passed_tests:.1f}/{total_tests} tests passed ({success_rate:.1f}%)")
        
        if success_rate >= 90:
            print("🎉 Excellent! All major functionality is working.")
        elif success_rate >= 75:
            print("✅ Good! Most functionality is working with minor issues.")
        elif success_rate >= 50:
            print("⚠️  Partial success. Some major issues need attention.")
        else:
            print("❌ Significant issues detected. Review the failures above.")
        
        print(f"\n🌐 API Documentation: {self.base_url}/docs")
        print("=" * 50)


async def main():
    """Main test runner."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Docker Integration Test Suite")
    parser.add_argument("--url", default="http://localhost:8082", 
                       help="Base URL of the Docker service")
    
    args = parser.parse_args()
    
    async with DockerIntegrationTester(args.url) as tester:
        await tester.run_all_tests()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n⏹️  Tests interrupted by user.")
    except Exception as e:
        print(f"\n💥 Unexpected error: {e}")
        sys.exit(1)
