"""
Event system — lightweight pub/sub for decoupling services.

💡 LEARNING: Event-driven architecture means:
   - When a lead is captured, we don't call follow-up code directly.
   - Instead, we EMIT an event: "lead.created"
   - Listeners (Celery tasks, automation engine) pick it up.
   - This keeps services independent — chatbot doesn't need to know
     about follow-ups, and follow-ups don't need to know about chatbot.
"""

from typing import Any, Callable, Dict, List
import logging

logger = logging.getLogger(__name__)

# Registry of event handlers
_handlers: Dict[str, List[Callable]] = {}


def on_event(event_name: str):
    """
    Decorator to register a function as an event handler.

    Usage:
        @on_event("lead.created")
        async def handle_new_lead(data):
            # Start follow-up sequence
            ...
    """
    def decorator(func: Callable):
        if event_name not in _handlers:
            _handlers[event_name] = []
        _handlers[event_name].append(func)
        return func
    return decorator


async def emit_event(event_name: str, data: Any = None):
    """
    Emit an event — all registered handlers will be called.

    Usage:
        await emit_event("lead.created", {"lead_id": 123, "tenant_id": 1})
    """
    handlers = _handlers.get(event_name, [])
    logger.info(f"Event '{event_name}' emitted → {len(handlers)} handler(s)")

    for handler in handlers:
        try:
            await handler(data)
        except Exception as e:
            logger.error(f"Error in handler for '{event_name}': {e}")


# ━━━━━━━━━━ Standard Event Names ━━━━━━━━━━
# Use these constants to avoid typos

class Events:
    LEAD_CREATED = "lead.created"
    LEAD_UPDATED = "lead.updated"
    LEAD_CONVERTED = "lead.converted"
    BOOKING_CREATED = "booking.created"
    BOOKING_CANCELLED = "booking.cancelled"
    MEMBER_CREATED = "member.created"
    MEMBER_INACTIVE = "member.inactive"
    MESSAGE_RECEIVED = "message.received"
    MESSAGE_SENT = "message.sent"
    CHECKIN_RECORDED = "checkin.recorded"
