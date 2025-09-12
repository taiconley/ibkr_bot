"""
Strategy models for the IBKR Trading Platform API.

This module contains Pydantic models for strategy-related API requests and responses.
"""

from pydantic import BaseModel
from typing import Dict, Any


class StrategyRequest(BaseModel):
    """Request model for strategy operations (placeholder)."""
    name: str
    parameters: Dict[str, Any] = {}


class StrategyResponse(BaseModel):
    """Response model for strategy data (placeholder)."""
    strategy_id: int
    name: str
    status: str
