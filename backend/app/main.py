"""
IBKR Trading Platform - FastAPI Main Application

This is the main entry point for the FastAPI application that provides
the REST API and WebSocket endpoints for the IBKR trading platform.
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.openapi.docs import get_swagger_ui_html, get_redoc_html
import uvicorn
import logging
from contextlib import asynccontextmanager

from app.config import settings
from app.database import init_db, close_db
from app.middleware import LoggingMiddleware, ErrorHandlingMiddleware, SecurityHeadersMiddleware, PerformanceMonitoringMiddleware, RequestSizeLimitMiddleware
from services.core.cache_manager import cache_manager
from services.core.event_system import event_dispatcher
from api.v1.endpoints import data, strategies, backtests, trading, system, auth, account
from api.websockets import live_data_ws, trading_ws

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager for startup and shutdown events."""
    # Startup
    logger.info("Starting IBKR Trading Platform...")
    
    # Initialize database
    await init_db()
    logger.info("Database initialized")
    
    # Initialize cache manager
    try:
        await cache_manager.initialize()
        logger.info("Cache manager initialized")
    except Exception as e:
        logger.warning(f"Cache manager initialization failed: {e}")
    
    # Initialize event dispatcher
    logger.info("Event dispatcher initialized")
    
    logger.info("IBKR Trading Platform startup complete")
    
    yield
    
    # Shutdown
    logger.info("Shutting down IBKR Trading Platform...")
    
    # Stop event dispatcher
    logger.info("Event dispatcher stopped")
    
    # Disconnect cache manager
    try:
        await cache_manager.close()
        logger.info("Cache manager disconnected")
    except Exception as e:
        logger.warning(f"Cache manager disconnect failed: {e}")
    
    # Close database
    await close_db()
    logger.info("Database connections closed")
    
    logger.info("IBKR Trading Platform shutdown complete")


# Create FastAPI application
app = FastAPI(
    title="IBKR Trading Platform API",
    description="""
    # IBKR Trading Platform API
    
    A comprehensive trading platform providing:
    
    ## Features
    - **Authentication**: JWT-based user authentication and authorization
    - **Data Services**: Historical and live market data management
    - **Strategy Development**: Framework for creating and managing trading strategies
    - **Backtesting**: Historical strategy simulation and performance analysis
    - **Live Trading**: Real-time strategy execution and portfolio management
    - **Risk Management**: Comprehensive risk monitoring and controls
    
    ## Authentication
    Most endpoints require authentication. Use the `/api/v1/auth/login` endpoint to obtain a JWT token,
    then include it in the `Authorization` header as `Bearer <token>`.
    
    ## Rate Limiting
    API requests are rate-limited to prevent abuse. Default limits:
    - General endpoints: 100 requests per minute
    - Sensitive endpoints: 10 requests per minute
    
    ## Error Handling
    All errors follow a consistent format with correlation IDs for tracing.
    
    ## WebSocket Endpoints
    Real-time data is available via WebSocket connections at `/ws/` endpoints.
    """,
    version="1.0.0",
    docs_url=None,  # Disable default docs
    redoc_url=None,  # Disable default redoc
    openapi_tags=[
        {
            "name": "authentication",
            "description": "User authentication and authorization endpoints"
        },
        {
            "name": "data",
            "description": "Market data management (historical and live data)"
        },
        {
            "name": "strategies",
            "description": "Trading strategy development and management"
        },
        {
            "name": "backtests",
            "description": "Strategy backtesting and performance analysis"
        },
        {
            "name": "trading",
            "description": "Live trading and portfolio management"
        },
        {
            "name": "system",
            "description": "System administration and monitoring"
        },
        {
            "name": "health",
            "description": "Health check and status endpoints"
        },
        {
            "name": "api-info",
            "description": "API information and discovery"
        }
    ],
    contact={
        "name": "IBKR Trading Platform",
        "email": "support@ibkr-platform.com",
    },
    license_info={
        "name": "MIT",
        "url": "https://opensource.org/licenses/MIT",
    },
    servers=[
        {
            "url": "http://localhost:8082",
            "description": "Development server"
        },
        {
            "url": "https://api.ibkr-platform.com",
            "description": "Production server"
        }
    ],
    lifespan=lifespan
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(RequestSizeLimitMiddleware, max_size=10 * 1024 * 1024)  # 10MB limit
app.add_middleware(PerformanceMonitoringMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(LoggingMiddleware)
app.add_middleware(ErrorHandlingMiddleware)

# Include API routers
app.include_router(auth.router, prefix="/api/v1/auth", tags=["authentication"])
app.include_router(data.router, prefix="/api/v1/data", tags=["data"])
app.include_router(account.router, prefix="/api/v1/account", tags=["account"])
app.include_router(strategies.router, prefix="/api/v1/strategies", tags=["strategies"])
app.include_router(backtests.router, prefix="/api/v1/backtests", tags=["backtests"])
app.include_router(trading.router, prefix="/api/v1/trading", tags=["trading"])
app.include_router(system.router, prefix="/api/v1/system", tags=["system"])

# Include WebSocket routers
app.include_router(live_data_ws.router, prefix="/ws")
app.include_router(trading_ws.router, prefix="/ws")


@app.get("/api", tags=["api-info"])
async def api_info():
    """API discovery endpoint with version and documentation links."""
    return {
        "name": "IBKR Trading Platform API",
        "version": "1.0.0",
        "description": "Comprehensive trading platform with strategy development, backtesting, and live trading capabilities",
        "documentation": {
            "swagger": "/docs",
            "redoc": "/redoc",
            "openapi": "/openapi.json"
        },
        "endpoints": {
            "health": "/api/v1/system/health",
            "status": "/api/v1/system/status",
            "data": "/api/v1/data/",
            "account": "/api/v1/account/",
            "strategies": "/api/v1/strategies/",
            "backtests": "/api/v1/backtests/",
            "trading": "/api/v1/trading/"
        }
    }


@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui_html():
    """Custom Swagger UI with relaxed CSP."""
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title=f"{app.title} - Swagger UI",
        swagger_js_url="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js",
        swagger_css_url="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css",
        swagger_favicon_url="https://fastapi.tiangolo.com/img/favicon.png",
    )


@app.get("/redoc", include_in_schema=False)
async def redoc_html():
    """Custom ReDoc documentation."""
    return get_redoc_html(
        openapi_url="/openapi.json",
        title=f"{app.title} - ReDoc",
        redoc_js_url="https://cdn.jsdelivr.net/npm/redoc@2.1.0/bundles/redoc.standalone.js",
    )


@app.get("/health", tags=["health"])
async def health_check():
    """Simple health check endpoint."""
    return {"status": "healthy", "service": "ibkr-trading-platform"}


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level="info" if settings.DEBUG else "warning"
    )
# Test hot reload
