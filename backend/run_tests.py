#!/usr/bin/env python3
"""
Comprehensive test runner for the IBKR Trading Platform API.

This script runs all tests with comprehensive coverage reporting and
provides detailed results for the data management API endpoints.
"""

import sys
import os
import subprocess
import argparse
from pathlib import Path

# Add backend to path
backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))


def run_command(cmd, description):
    """Run a command and return the result."""
    print(f"\n🔄 {description}")
    print("=" * 50)
    
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            cwd=backend_dir
        )
        
        if result.stdout:
            print(result.stdout)
        
        if result.stderr:
            print("STDERR:", result.stderr)
        
        if result.returncode == 0:
            print(f"✅ {description} completed successfully")
        else:
            print(f"❌ {description} failed with return code {result.returncode}")
        
        return result.returncode == 0
    
    except Exception as e:
        print(f"❌ Error running {description}: {e}")
        return False


def install_test_dependencies():
    """Install test dependencies."""
    dependencies = [
        "pytest>=7.0.0",
        "pytest-asyncio>=0.21.0",
        "pytest-cov>=4.0.0",
        "pytest-mock>=3.10.0",
        "httpx>=0.24.0",
        "pytest-xdist>=3.0.0",  # For parallel testing
        "pytest-html>=3.1.0",  # For HTML reports
    ]
    
    print("📦 Installing test dependencies...")
    for dep in dependencies:
        cmd = f"pip install {dep}"
        if not run_command(cmd, f"Installing {dep}"):
            print(f"⚠️  Warning: Failed to install {dep}")
    
    return True


def run_linting():
    """Run code linting."""
    linting_commands = [
        ("flake8 --max-line-length=120 --ignore=E203,W503 tests/", "Flake8 linting"),
        ("black --check --diff tests/", "Black formatting check"),
        ("isort --check-only --diff tests/", "Import sorting check"),
    ]
    
    success = True
    for cmd, desc in linting_commands:
        if not run_command(cmd, desc):
            success = False
    
    return success


def run_unit_tests(verbose=False, coverage=False, parallel=False):
    """Run unit tests."""
    cmd_parts = ["python", "-m", "pytest"]
    
    if verbose:
        cmd_parts.append("-v")
    
    if coverage:
        cmd_parts.extend([
            "--cov=api",
            "--cov=services",
            "--cov-report=html:htmlcov",
            "--cov-report=term-missing",
            "--cov-report=xml"
        ])
    
    if parallel:
        cmd_parts.extend(["-n", "auto"])
    
    # Add test directories
    cmd_parts.extend([
        "tests/test_api/",
        "tests/test_websockets/",
        "--html=test_report.html",
        "--self-contained-html"
    ])
    
    cmd = " ".join(cmd_parts)
    return run_command(cmd, "Running unit tests")


def run_integration_tests():
    """Run integration tests."""
    cmd = "python -m pytest tests/test_api/test_data_endpoints.py::TestDataEndpointsIntegration -v"
    return run_command(cmd, "Running integration tests")


def run_performance_tests():
    """Run performance tests."""
    cmd = "python -m pytest tests/ -k 'performance' -v --tb=short"
    return run_command(cmd, "Running performance tests")


def run_specific_test_suite(suite_name):
    """Run a specific test suite."""
    suite_map = {
        "data": "tests/test_api/test_data_endpoints.py",
        "account": "tests/test_api/test_account_endpoints.py",
        "websockets": "tests/test_websockets/test_live_data_ws.py",
        "all": "tests/"
    }
    
    if suite_name not in suite_map:
        print(f"❌ Unknown test suite: {suite_name}")
        print(f"Available suites: {', '.join(suite_map.keys())}")
        return False
    
    cmd = f"python -m pytest {suite_map[suite_name]} -v"
    return run_command(cmd, f"Running {suite_name} tests")


def generate_test_report():
    """Generate comprehensive test report."""
    print("\n📊 Generating Test Report")
    print("=" * 50)
    
    # Count test files and functions
    test_files = list(Path("tests").rglob("test_*.py"))
    total_test_functions = 0
    
    for test_file in test_files:
        try:
            with open(test_file, 'r') as f:
                content = f.read()
                total_test_functions += content.count("def test_")
        except Exception as e:
            print(f"Warning: Could not read {test_file}: {e}")
    
    print(f"📁 Total test files: {len(test_files)}")
    print(f"🧪 Total test functions: {total_test_functions}")
    
    # List test files
    print("\n📋 Test Files:")
    for test_file in test_files:
        rel_path = test_file.relative_to(Path("tests"))
        print(f"  • {rel_path}")
    
    return True


def main():
    """Main test runner."""
    parser = argparse.ArgumentParser(description="IBKR Trading Platform Test Runner")
    parser.add_argument("--suite", choices=["data", "account", "websockets", "all"], 
                       default="all", help="Test suite to run")
    parser.add_argument("--coverage", action="store_true", help="Generate coverage report")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    parser.add_argument("--parallel", "-p", action="store_true", help="Run tests in parallel")
    parser.add_argument("--lint", action="store_true", help="Run linting checks")
    parser.add_argument("--install-deps", action="store_true", help="Install test dependencies")
    parser.add_argument("--integration", action="store_true", help="Run integration tests only")
    parser.add_argument("--performance", action="store_true", help="Run performance tests only")
    parser.add_argument("--report", action="store_true", help="Generate test report only")
    
    args = parser.parse_args()
    
    print("🚀 IBKR Trading Platform - Comprehensive Test Suite")
    print("=" * 60)
    
    success = True
    
    # Install dependencies if requested
    if args.install_deps:
        if not install_test_dependencies():
            success = False
    
    # Generate report only
    if args.report:
        return generate_test_report()
    
    # Run linting if requested
    if args.lint:
        if not run_linting():
            success = False
    
    # Run specific test types
    if args.integration:
        success = run_integration_tests()
    elif args.performance:
        success = run_performance_tests()
    else:
        # Run specified test suite
        if args.suite == "all":
            success = run_unit_tests(args.verbose, args.coverage, args.parallel)
        else:
            success = run_specific_test_suite(args.suite)
    
    # Generate report
    generate_test_report()
    
    # Summary
    print("\n" + "=" * 60)
    if success:
        print("🎉 All tests completed successfully!")
        print("\n📊 Test Artifacts Generated:")
        
        artifacts = [
            ("test_report.html", "HTML test report"),
            ("htmlcov/index.html", "Coverage report (if --coverage used)"),
            ("coverage.xml", "Coverage XML (if --coverage used)")
        ]
        
        for artifact, description in artifacts:
            if Path(artifact).exists():
                print(f"  ✅ {artifact} - {description}")
            else:
                print(f"  ⚪ {artifact} - {description} (not generated)")
        
        print(f"\n🔍 View HTML report: file://{backend_dir.absolute()}/test_report.html")
        if Path("htmlcov/index.html").exists():
            print(f"📈 View coverage report: file://{backend_dir.absolute()}/htmlcov/index.html")
        
    else:
        print("❌ Some tests failed. Check the output above for details.")
        sys.exit(1)


if __name__ == "__main__":
    main()
