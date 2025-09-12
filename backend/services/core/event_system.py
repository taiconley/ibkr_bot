"""
Event system for the IBKR Trading Platform.

This module provides a lightweight event dispatcher for decoupled
communication between different components of the system.
"""

import asyncio
from typing import Dict, List, Callable, Any, Optional
from datetime import datetime
import logging
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class EventType(str, Enum):
    """Standard event types."""
    # Data events
    DATA_UPDATED = "data.updated"
    DATA_ERROR = "data.error"
    CACHE_HIT = "cache.hit"
    CACHE_MISS = "cache.miss"
    
    # Connection events
    CONNECTION_ESTABLISHED = "connection.established"
    CONNECTION_LOST = "connection.lost"
    CONNECTION_ERROR = "connection.error"
    
    # Trading events
    ORDER_PLACED = "order.placed"
    ORDER_FILLED = "order.filled"
    ORDER_CANCELLED = "order.cancelled"
    ORDER_ERROR = "order.error"
    
    # Strategy events
    STRATEGY_STARTED = "strategy.started"
    STRATEGY_STOPPED = "strategy.stopped"
    STRATEGY_ERROR = "strategy.error"
    SIGNAL_GENERATED = "signal.generated"
    
    # System events
    SYSTEM_STARTUP = "system.startup"
    SYSTEM_SHUTDOWN = "system.shutdown"
    SYSTEM_ERROR = "system.error"
    HEALTH_CHECK = "system.health_check"


@dataclass
class Event:
    """Event data structure."""
    event_type: str
    data: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)
    source: Optional[str] = None
    correlation_id: Optional[str] = None


@dataclass
class MarketDataEvent(Event):
    """Market data event."""
    symbol: str = ""
    data_type: str = ""
    
    def __post_init__(self):
        if not hasattr(self, 'event_type') or not self.event_type:
            self.event_type = EventType.DATA_UPDATED


@dataclass
class AccountUpdateEvent(Event):
    """Account update event."""
    account_id: str = ""
    update_type: str = ""
    
    def __post_init__(self):
        if not hasattr(self, 'event_type') or not self.event_type:
            self.event_type = EventType.DATA_UPDATED


class EventDispatcher:
    """
    Async event dispatcher with support for wildcards and error handling.
    """
    
    def __init__(self):
        self._listeners: Dict[str, List[Callable]] = {}
        self._wildcard_listeners: List[Callable] = []
        self._event_history: List[Event] = []
        self._max_history = 1000
        self._stats = {
            "events_dispatched": 0,
            "listeners_called": 0,
            "errors": 0
        }
    
    def subscribe(self, event_type: str, callback: Callable[[Event], Any]) -> None:
        """
        Subscribe to an event type.
        
        Args:
            event_type: Event type to listen for (supports wildcards with *)
            callback: Function to call when event occurs
        """
        if event_type == "*":
            self._wildcard_listeners.append(callback)
        else:
            if event_type not in self._listeners:
                self._listeners[event_type] = []
            self._listeners[event_type].append(callback)
        
        logger.debug(f"Subscribed to event type: {event_type}")
    
    def unsubscribe(self, event_type: str, callback: Callable[[Event], Any]) -> None:
        """
        Unsubscribe from an event type.
        
        Args:
            event_type: Event type to stop listening for
            callback: Function to remove
        """
        if event_type == "*":
            if callback in self._wildcard_listeners:
                self._wildcard_listeners.remove(callback)
        else:
            if event_type in self._listeners and callback in self._listeners[event_type]:
                self._listeners[event_type].remove(callback)
                if not self._listeners[event_type]:
                    del self._listeners[event_type]
        
        logger.debug(f"Unsubscribed from event type: {event_type}")
    
    async def dispatch(
        self,
        event_type: str,
        data: Dict[str, Any] = None,
        source: str = None,
        correlation_id: str = None
    ) -> None:
        """
        Dispatch an event to all registered listeners.
        
        Args:
            event_type: Type of event to dispatch
            data: Event data payload
            source: Source component that generated the event
            correlation_id: ID to correlate related events
        """
        event = Event(
            event_type=event_type,
            data=data or {},
            source=source,
            correlation_id=correlation_id
        )
        
        await self._dispatch_event(event)
    
    async def dispatch_event(self, event: Event) -> None:
        """
        Dispatch a pre-constructed event.
        
        Args:
            event: Event object to dispatch
        """
        await self._dispatch_event(event)
    
    async def _dispatch_event(self, event: Event) -> None:
        """Internal event dispatch logic."""
        try:
            # Add to history
            self._event_history.append(event)
            if len(self._event_history) > self._max_history:
                self._event_history.pop(0)
            
            self._stats["events_dispatched"] += 1
            
            # Find matching listeners
            listeners = []
            
            # Exact match listeners
            if event.event_type in self._listeners:
                listeners.extend(self._listeners[event.event_type])
            
            # Wildcard listeners
            listeners.extend(self._wildcard_listeners)
            
            # Pattern matching listeners (e.g., "data.*" matches "data.updated")
            for pattern, pattern_listeners in self._listeners.items():
                if self._match_pattern(pattern, event.event_type):
                    listeners.extend(pattern_listeners)
            
            # Call all listeners
            if listeners:
                await self._call_listeners(event, listeners)
            
            logger.debug(f"Dispatched event {event.event_type} to {len(listeners)} listeners")
            
        except Exception as e:
            self._stats["errors"] += 1
            logger.error(f"Error dispatching event {event.event_type}: {e}")
    
    async def _call_listeners(self, event: Event, listeners: List[Callable]) -> None:
        """Call all listeners for an event."""
        tasks = []
        
        for listener in listeners:
            try:
                if asyncio.iscoroutinefunction(listener):
                    tasks.append(listener(event))
                else:
                    # Run sync function in thread pool to avoid blocking
                    tasks.append(asyncio.get_event_loop().run_in_executor(None, listener, event))
                
                self._stats["listeners_called"] += 1
                
            except Exception as e:
                self._stats["errors"] += 1
                logger.error(f"Error calling event listener: {e}")
        
        # Execute all listeners concurrently
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
    
    def _match_pattern(self, pattern: str, event_type: str) -> bool:
        """Check if event type matches a pattern."""
        if "*" not in pattern:
            return False
        
        # Simple wildcard matching
        if pattern.endswith("*"):
            prefix = pattern[:-1]
            return event_type.startswith(prefix)
        elif pattern.startswith("*"):
            suffix = pattern[1:]
            return event_type.endswith(suffix)
        else:
            # More complex patterns could be implemented here
            return False
    
    def get_listeners_count(self, event_type: str = None) -> int:
        """
        Get the number of listeners for an event type.
        
        Args:
            event_type: Event type to check (None for total)
            
        Returns:
            Number of listeners
        """
        if event_type is None:
            total = len(self._wildcard_listeners)
            for listeners in self._listeners.values():
                total += len(listeners)
            return total
        elif event_type == "*":
            return len(self._wildcard_listeners)
        else:
            return len(self._listeners.get(event_type, []))
    
    def get_event_history(self, limit: int = 100) -> List[Event]:
        """
        Get recent event history.
        
        Args:
            limit: Maximum number of events to return
            
        Returns:
            List of recent events
        """
        return self._event_history[-limit:] if limit > 0 else self._event_history[:]
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get event system statistics.
        
        Returns:
            Dictionary with statistics
        """
        return {
            **self._stats,
            "total_listeners": self.get_listeners_count(),
            "event_types": list(self._listeners.keys()),
            "history_size": len(self._event_history)
        }
    
    def clear_history(self) -> None:
        """Clear event history."""
        self._event_history.clear()
        logger.debug("Event history cleared")
    
    def clear_listeners(self) -> None:
        """Clear all listeners."""
        self._listeners.clear()
        self._wildcard_listeners.clear()
        logger.debug("All event listeners cleared")


# Convenience functions for common events

async def emit_data_updated(
    dispatcher: EventDispatcher,
    symbol: str,
    data_type: str,
    count: int,
    source: str = "data_service"
) -> None:
    """Emit data updated event."""
    await dispatcher.dispatch(
        EventType.DATA_UPDATED,
        {
            "symbol": symbol,
            "data_type": data_type,
            "count": count
        },
        source=source
    )


async def emit_connection_event(
    dispatcher: EventDispatcher,
    event_type: str,
    service: str,
    status: str,
    error: str = None
) -> None:
    """Emit connection-related event."""
    data = {
        "service": service,
        "status": status
    }
    if error:
        data["error"] = error
    
    await dispatcher.dispatch(event_type, data, source="connection_manager")


async def emit_order_event(
    dispatcher: EventDispatcher,
    event_type: str,
    order_id: str,
    symbol: str,
    action: str,
    quantity: int,
    price: float = None,
    error: str = None
) -> None:
    """Emit order-related event."""
    data = {
        "order_id": order_id,
        "symbol": symbol,
        "action": action,
        "quantity": quantity
    }
    if price:
        data["price"] = price
    if error:
        data["error"] = error
    
    await dispatcher.dispatch(event_type, data, source="trading_service")


async def emit_strategy_event(
    dispatcher: EventDispatcher,
    event_type: str,
    strategy_id: str,
    strategy_name: str,
    data: Dict[str, Any] = None
) -> None:
    """Emit strategy-related event."""
    event_data = {
        "strategy_id": strategy_id,
        "strategy_name": strategy_name
    }
    if data:
        event_data.update(data)
    
    await dispatcher.dispatch(event_type, event_data, source="strategy_service")


# Global event dispatcher instance
event_dispatcher = EventDispatcher()