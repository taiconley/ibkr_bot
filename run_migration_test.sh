#!/bin/bash

# IBKR Trading Platform - Migration Test Script
# This script runs database migrations and tests using Docker Compose

set -e

echo "🚀 IBKR Trading Platform - Phase 1.2 Migration Test"
echo "=================================================="

# Check if Docker Compose is available
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed or not in PATH"
    exit 1
fi

# Start PostgreSQL service
echo "📦 Starting PostgreSQL service..."
docker compose up -d postgres

# Wait for PostgreSQL to be ready
echo "⏳ Waiting for PostgreSQL to be ready..."
sleep 10

# Check PostgreSQL health
echo "🔍 Checking PostgreSQL health..."
docker compose exec postgres pg_isready -U ibkr_user -d ibkr_data

# Run Alembic migrations
echo "🔄 Running database migrations..."
docker compose run --rm backend alembic -c /app/../db/alembic.ini upgrade head

# Run database test
echo "🧪 Running database tests..."
docker compose run --rm backend python /app/../test_database.py

# Show database stats
echo "📊 Database Statistics:"
docker compose exec postgres psql -U ibkr_user -d ibkr_data -c "
SELECT 
    schemaname,
    tablename,
    n_tup_ins as inserts,
    n_tup_upd as updates,
    n_tup_del as deletes
FROM pg_stat_user_tables 
WHERE schemaname IN ('market_data', 'strategies', 'system')
ORDER BY schemaname, tablename;
"

echo "✅ Phase 1.2 Migration Test Complete!"
echo ""
echo "Next steps:"
echo "- Review migration results above"
echo "- Check for any errors in the logs"
echo "- Proceed to Phase 1.3 if all tests pass"
