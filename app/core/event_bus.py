"""EventBus - Real-time event broadcasting for the orchestrator"""
import asyncio
import logging
from typing import Set, Dict, Any, List
from datetime import datetime

logger = logging.getLogger(__name__)

class EventBus:
    """Lightweight asyncio pub/sub for streaming orchestrator events to WebSocket clients"""

    def __init__(self):
        self._subscribers: Set[asyncio.Queue] = set()

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=100)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue):
        self._subscribers.discard(q)

    async def emit(self, event_type: str, data: Dict[str, Any]):
        event = {
            "type": event_type,
            "timestamp": datetime.utcnow().isoformat(),
            "data": data
        }
        dead = set()
        for q in self._subscribers:
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                dead.add(q)
        for q in dead:
            self._subscribers.discard(q)

# Global singleton
event_bus = EventBus()
