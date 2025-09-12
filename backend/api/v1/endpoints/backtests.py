"""
Backtest API endpoints for the IBKR Trading Platform.

This module provides REST API endpoints for backtesting management,
execution, and results analysis.
"""

from fastapi import APIRouter
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/")
async def get_backtests():
    """Get all backtests (placeholder)."""
    return {"message": "Backtest endpoints - coming in Phase 4"}


@router.post("/")
async def create_backtest():
    """Create a new backtest (placeholder)."""
    return {"message": "Backtest creation - coming in Phase 4"}
