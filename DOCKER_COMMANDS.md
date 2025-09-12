# Docker Compose Commands Reference

This document provides the correct modern Docker Compose commands for the IBKR Trading Platform.

## Prerequisites

1. **Create your `.env` file** from the example:
   ```bash
   cp .env.example .env
   # Edit .env with your secure credentials
   ```

2. **Ensure TWS/IB Gateway is running** on your host machine (for IBKR connection)

## Production Commands

### Start All Services
```bash
docker compose up --build
```

### Start in Background (Detached)
```bash
docker compose up -d --build
```

### View Logs
```bash
# All services
docker compose logs -f

# Specific service
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f postgres
```

### Stop All Services
```bash
docker compose down
```

### Stop and Remove Volumes (Clean Reset)
```bash
docker compose down -v
```

## Development Commands

### Start Development Environment (Hot Reload)
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build
```

### Start Development in Background
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build
```

### Development Logs
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml logs -f
```

### Stop Development Environment
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml down
```

## Individual Service Commands

### Start Only Database
```bash
docker compose up postgres redis
```

### Start Only Backend (with dependencies)
```bash
docker compose up postgres redis backend
```

### Restart a Single Service
```bash
docker compose restart backend
```

### Rebuild and Start a Single Service
```bash
docker compose up --build backend
```

## Database Management

### Connect to PostgreSQL
```bash
docker exec -it ibkr-postgres psql -U ${DB_USER} -d ${DB_NAME}
```

### Database Backup
```bash
docker exec ibkr-postgres pg_dump -U ${DB_USER} ${DB_NAME} > backup.sql
```

### Database Restore
```bash
cat backup.sql | docker exec -i ibkr-postgres psql -U ${DB_USER} -d ${DB_NAME}
```

### Connect to Redis
```bash
docker exec -it ibkr-redis redis-cli
```

## Debugging Commands

### Execute Shell in Container
```bash
# Backend container
docker exec -it ibkr-backend bash

# Frontend container  
docker exec -it ibkr-frontend sh

# Database container
docker exec -it ibkr-postgres bash
```

### View Container Status
```bash
docker compose ps
```

### View Resource Usage
```bash
docker compose top
```

### View Container Configuration
```bash
docker compose config
```

## Cleanup Commands

### Remove Stopped Containers
```bash
docker compose rm
```

### Remove Images
```bash
docker compose down --rmi all
```

### Complete Cleanup (Containers, Networks, Volumes, Images)
```bash
docker compose down -v --rmi all --remove-orphans
```

### System Cleanup (All Docker Resources)
```bash
docker system prune -a --volumes
```

## Environment-Specific Commands

### Production Build
```bash
docker compose build --no-cache
docker compose up -d
```

### Development with Live Reload
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build
```

### Testing Environment
```bash
# Set test environment variables
export NODE_ENV=test
export DEBUG=false
docker compose up --build
```

## Troubleshooting Commands

### View Service Health
```bash
docker compose ps
docker inspect ibkr-backend --format='{{.State.Health.Status}}'
```

### Check Network Connectivity
```bash
docker exec ibkr-backend ping postgres
docker exec ibkr-backend ping redis
```

### View Environment Variables
```bash
docker exec ibkr-backend env | grep -E "(DB_|REDIS_|IB_)"
```

### Force Rebuild Without Cache
```bash
docker compose build --no-cache
docker compose up --force-recreate
```

## Quick Reference

| Command | Description |
|---------|-------------|
| `docker compose up` | Start all services |
| `docker compose up -d` | Start in background |
| `docker compose down` | Stop all services |
| `docker compose logs -f` | Follow logs |
| `docker compose ps` | Show running containers |
| `docker compose restart <service>` | Restart specific service |
| `docker compose exec <service> bash` | Shell into container |

## Notes

- **Modern Docker Compose**: Use `docker compose` (with space) not `docker-compose` (with hyphen)
- **Environment Variables**: All sensitive data comes from `.env` file
- **Development**: Always use the dev override file for hot reload
- **Production**: Use the main compose file for optimized builds
- **Cleanup**: Regular cleanup prevents disk space issues
