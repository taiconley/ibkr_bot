"""
Backtest models for the IBKR Trading Platform API.

This module contains Pydantic models for backtest-related API requests and responses.
"""

from pydantic import BaseModel
from typing import Dict, Any


class BacktestRequest(BaseModel):
    """Request model for backtest operations (placeholder)."""
    strategy_id: int
    parameters: Dict[str, Any] = {}


class BacktestResponse(BaseModel):
    """Response model for backtest data (placeholder)."""
    backtest_id: int
    strategy_id: int
    status: str
