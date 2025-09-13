#!/usr/bin/env python3
"""
Simple Docker Integration Test using only standard library.
Tests the IBKR Trading Platform APIs from within Docker container.
"""

import json
import sys
import time
from urllib.request import urlopen, Request
from urllib.error import HTTPError, URLError
from datetime import datetime, timedelta


class SimpleDockerTester:
    """Simple tester using only standard library."""
    
    def __init__(self, base_url="http://localhost:8000"):
        self.base_url = base_url
        self.test_results = {}
    
    def make_request(self, method, endpoint, data=None, headers=None):
        """Make HTTP request using urllib."""
        url = f"{self.base_url}{endpoint}"
        
        if headers is None:
            headers = {"Content-Type": "application/json"}
        
        try:
            if data:
                data = json.dumps(data).encode('utf-8')
            
            req = Request(url, data=data, headers=headers, method=method)
            
            with urlopen(req, timeout=10) as response:
                response_data = response.read().decode('utf-8')
                return {
                    "status": response.status,
                    "data": json.loads(response_data) if response_data else {},
                    "success": True
                }
                
        except HTTPError as e:
            try:
                error_data = e.read().decode('utf-8')
                return {
                    "status": e.code,
                    "data": json.loads(error_data) if error_data else {},
                    "success": False,
                    "error": f"HTTP {e.code}"
                }
            except:
                return {
                    "status": e.code,
                    "data": {},
                    "success": False,
                    "error": f"HTTP {e.code}"
                }
        except URLError as e:
            return {
                "status": 0,
                "data": {},
                "success": False,
                "error": f"Connection error: {e.reason}"
            }
        except Exception as e:
            return {
                "status": 0,
                "data": {},
                "success": False,
                "error": str(e)
            }
    
    def test_system_health(self):
        """Test system health endpoints."""
        print("\n🏥 Testing System Health")
        print("-" * 40)
        
        endpoints = [
            "/health",
            "/api/v1/system/health",
            "/api/v1/data/health",
            "/api/v1/account/health"
        ]
        
        results = {}
        for endpoint in endpoints:
            result = self.make_request("GET", endpoint)
            
            if result["success"] and result["status"] == 200:
                print(f"  ✅ {endpoint}: Healthy")
                results[endpoint] = "healthy"
            else:
                print(f"  ❌ {endpoint}: {result['error']} (Status: {result['status']})")
                results[endpoint] = f"failed: {result['error']}"
        
        self.test_results["system_health"] = results
        return results
    
    def test_historical_data(self):
        """Test historical data endpoints."""
        print("\n📊 Testing Historical Data")
        print("-" * 40)
        
        results = {}
        
        # Test single symbol historical data
        payload = {
            "symbol": "AAPL",
            "start_date": (datetime.now() - timedelta(days=30)).isoformat(),
            "end_date": datetime.now().isoformat(),
            "bar_size": "1 day",
            "data_type": "TRADES"
        }
        
        result = self.make_request("POST", "/api/v1/data/historical", payload)
        
        if result["success"] and result["status"] == 200:
            bars_count = result["data"].get("total_bars", 0)
            print(f"  ✅ Historical data: {bars_count} bars retrieved for AAPL")
            results["historical_single"] = f"success: {bars_count} bars"
        else:
            print(f"  ❌ Historical data: {result['error']}")
            results["historical_single"] = f"failed: {result['error']}"
        
        # Test bulk historical data
        bulk_payload = {
            "symbols": ["AAPL", "GOOGL"],
            "start_date": (datetime.now() - timedelta(days=7)).isoformat(),
            "end_date": datetime.now().isoformat(),
            "bar_size": "1 day",
            "data_type": "TRADES"
        }
        
        result = self.make_request("POST", "/api/v1/data/historical/bulk", bulk_payload)
        
        if result["success"] and result["status"] == 200:
            successful = len(result["data"].get("successful_symbols", []))
            total_bars = result["data"].get("total_bars", 0)
            print(f"  ✅ Bulk historical: {successful} symbols, {total_bars} total bars")
            results["historical_bulk"] = f"success: {successful} symbols"
        else:
            print(f"  ❌ Bulk historical: {result['error']}")
            results["historical_bulk"] = f"failed: {result['error']}"
        
        self.test_results["historical_data"] = results
        return results
    
    def test_account_endpoints(self):
        """Test account management endpoints."""
        print("\n💰 Testing Account Endpoints")
        print("-" * 40)
        
        results = {}
        
        # Test account summary
        result = self.make_request("GET", "/api/v1/account/summary")
        
        if result["success"] and result["status"] == 200:
            account_id = result["data"].get("account_id", "Unknown")
            net_liquidation = result["data"].get("net_liquidation", 0)
            print(f"  ✅ Account summary: {account_id}, Net: ${float(net_liquidation):,.2f}")
            results["account_summary"] = f"success: {account_id}"
        else:
            print(f"  ❌ Account summary: {result['error']}")
            results["account_summary"] = f"failed: {result['error']}"
        
        # Test positions
        result = self.make_request("GET", "/api/v1/account/positions")
        
        if result["success"] and result["status"] == 200:
            position_count = len(result["data"])
            print(f"  ✅ Positions: {position_count} positions found")
            results["positions"] = f"success: {position_count} positions"
        else:
            print(f"  ❌ Positions: {result['error']}")
            results["positions"] = f"failed: {result['error']}"
        
        # Test portfolio value
        result = self.make_request("GET", "/api/v1/account/portfolio-value")
        
        if result["success"] and result["status"] == 200:
            total_value = result["data"].get("total_value", 0)
            print(f"  ✅ Portfolio value: ${float(total_value):,.2f}")
            results["portfolio_value"] = f"success: ${float(total_value):,.2f}"
        else:
            print(f"  ❌ Portfolio value: {result['error']}")
            results["portfolio_value"] = f"failed: {result['error']}"
        
        self.test_results["account_endpoints"] = results
        return results
    
    def test_live_data_endpoints(self):
        """Test live data endpoints."""
        print("\n📡 Testing Live Data Endpoints")
        print("-" * 40)
        
        results = {}
        
        # Test live data subscription
        payload = {
            "symbols": ["AAPL"],
            "data_types": ["quotes"]
        }
        
        result = self.make_request("POST", "/api/v1/data/subscribe", payload)
        
        if result["success"] and result["status"] == 200:
            subscription_id = result["data"].get("subscription_id")
            subscribed_count = len(result["data"].get("subscribed_symbols", []))
            print(f"  ✅ Live data subscription: {subscribed_count} symbols subscribed")
            results["live_subscription"] = f"success: {subscribed_count} symbols"
        else:
            print(f"  ❌ Live data subscription: {result['error']}")
            results["live_subscription"] = f"failed: {result['error']}"
        
        # Test active subscriptions
        result = self.make_request("GET", "/api/v1/data/live/subscriptions")
        
        if result["success"] and result["status"] == 200:
            subscription_count = len(result["data"])
            print(f"  ✅ Active subscriptions: {subscription_count} found")
            results["active_subscriptions"] = f"success: {subscription_count} active"
        else:
            print(f"  ❌ Active subscriptions: {result['error']}")
            results["active_subscriptions"] = f"failed: {result['error']}"
        
        self.test_results["live_data"] = results
        return results
    
    def test_api_documentation(self):
        """Test API documentation endpoints."""
        print("\n📚 Testing API Documentation")
        print("-" * 40)
        
        results = {}
        
        endpoints = [
            ("/api", "API info"),
            ("/openapi.json", "OpenAPI spec")
        ]
        
        for endpoint, description in endpoints:
            result = self.make_request("GET", endpoint)
            
            if result["success"] and result["status"] == 200:
                print(f"  ✅ {description}: Available")
                results[endpoint] = "available"
            else:
                print(f"  ❌ {description}: {result['error']}")
                results[endpoint] = f"failed: {result['error']}"
        
        self.test_results["api_documentation"] = results
        return results
    
    def run_all_tests(self):
        """Run all tests."""
        print("🐳 Docker Container Integration Tests")
        print("=" * 50)
        print(f"Testing backend service at: {self.base_url}")
        print(f"Test started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # Run all test suites
        self.test_system_health()
        self.test_historical_data()
        self.test_account_endpoints()
        self.test_live_data_endpoints()
        self.test_api_documentation()
        
        # Print summary
        self.print_summary()
    
    def print_summary(self):
        """Print test summary."""
        print("\n" + "=" * 50)
        print("📋 TEST SUMMARY")
        print("=" * 50)
        
        total_tests = 0
        passed_tests = 0
        
        for category, tests in self.test_results.items():
            print(f"\n📁 {category.replace('_', ' ').title()}:")
            
            if isinstance(tests, dict):
                for test_name, result in tests.items():
                    total_tests += 1
                    if isinstance(result, str) and result.startswith("success"):
                        print(f"  ✅ {test_name}: PASS ({result})")
                        passed_tests += 1
                    elif isinstance(result, str) and "healthy" in result:
                        print(f"  ✅ {test_name}: PASS ({result})")
                        passed_tests += 1
                    elif isinstance(result, str) and "available" in result:
                        print(f"  ✅ {test_name}: PASS ({result})")
                        passed_tests += 1
                    else:
                        print(f"  ❌ {test_name}: FAIL ({result})")
        
        success_rate = (passed_tests / total_tests * 100) if total_tests > 0 else 0
        print(f"\n🎯 Overall: {passed_tests}/{total_tests} tests passed ({success_rate:.1f}%)")
        
        if success_rate >= 90:
            print("🎉 Excellent! All major functionality is working.")
        elif success_rate >= 75:
            print("✅ Good! Most functionality is working.")
        elif success_rate >= 50:
            print("⚠️  Partial success. Some issues need attention.")
        else:
            print("❌ Significant issues detected.")
        
        print(f"\n📊 API Documentation: http://localhost:8082/docs")
        print("=" * 50)


def main():
    """Main test runner."""
    tester = SimpleDockerTester()
    tester.run_all_tests()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n⏹️  Tests interrupted by user.")
    except Exception as e:
        print(f"\n💥 Unexpected error: {e}")
        sys.exit(1)
