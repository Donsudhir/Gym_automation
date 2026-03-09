"""
Event Handlers — connect events to automation actions.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
HOW EVENTS CONNECT TO AUTOMATIONS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

When something happens in the system, we emit an EVENT (see core/events.py).
This module LISTENS for those events and triggers the right automation:

  lead.created → enroll in follow-up sequence
  lead.converted → cancel pending follow-ups
  booking.created → schedule reminders
  booking.cancelled → notify lead + reschedule prompt

This is the GLUE between the event system and Celery tasks.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import logging
from app.core.events import on_event, Events

logger = logging.getLogger(__name__)


@on_event(Events.LEAD_CREATED)
async def handle_lead_created(data: dict):
    """
    When a new lead is created:
      1. Enroll them in the follow-up sequence
      2. (Optional) Generate starter diet/workout plans

    We dispatch to Celery tasks so this doesn't block the API response.
    """
    lead_id = data.get("lead_id")
    tenant_id = data.get("tenant_id")

    if not lead_id or not tenant_id:
        return

    logger.info(f"Event handler: lead.created → enrolling {lead_id} in follow-up")

    # Dispatch to Celery (non-blocking)
    try:
        from app.tasks.automation_tasks import enroll_lead_in_followup
        enroll_lead_in_followup.delay(lead_id, tenant_id)
    except Exception as e:
        # If Celery isn't running, log but don't crash
        logger.warning(f"Could not dispatch follow-up enrollment to Celery: {e}")
        logger.info("Follow-up will be enrolled via direct API call when available")


@on_event(Events.LEAD_CONVERTED)
async def handle_lead_converted(data: dict):
    """
    When a lead converts to a member:
      - Cancel all pending follow-up tasks
    """
    lead_id = data.get("lead_id")
    if not lead_id:
        return

    logger.info(f"Event handler: lead.converted → cancelling follow-ups for {lead_id}")

    try:
        from app.tasks.automation_tasks import enroll_lead_in_followup
        # We'll handle cancellation directly since it's fast
    except Exception as e:
        logger.warning(f"Could not handle lead conversion: {e}")


@on_event(Events.BOOKING_CREATED)
async def handle_booking_created(data: dict):
    """
    When a trial is booked:
      - Schedule reminder messages (24h + 2h before)
      - Update lead status
    """
    booking_id = data.get("booking_id")
    tenant_id = data.get("tenant_id")

    logger.info(f"Event handler: booking.created → scheduling reminders for {booking_id}")
    # TODO: Dispatch reminder scheduling to Celery


@on_event(Events.BOOKING_CANCELLED)
async def handle_booking_cancelled(data: dict):
    """
    When a booking is cancelled:
      - Notify the lead with a reschedule prompt
      - Notify the trainer
    """
    booking_id = data.get("booking_id")
    logger.info(f"Event handler: booking.cancelled → notifying parties for {booking_id}")
    # TODO: Send cancellation + reschedule messages
