"""
Celery Tasks for Follow-Ups, Retention, and Motivation.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
HOW CELERY TASKS WORK
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Celery runs these functions in the BACKGROUND, separate from the API server.
Two types:

  1. PERIODIC TASKS (Celery Beat):
     - process_scheduled_follow_ups: every 30 min
     - send_daily_motivation: daily at 7 AM
     - check_inactive_members: daily at 9 AM

  2. ON-DEMAND TASKS (triggered by events):
     - enroll_lead_in_followup: when lead.created event fires
     - generate_plans_for_lead: generates diet + workout plans

These are defined in celery_app.py beat_schedule and auto-discovered.

💡 LEARNING: Celery tasks must be SYNCHRONOUS (not async).
   We use asyncio.run() to bridge from sync Celery to our async code.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import asyncio
import logging
import uuid

from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


def _run_async(coro):
    """Helper to run async code from synchronous Celery tasks."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PERIODIC: Process scheduled follow-ups (every 30 min)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@celery_app.task(name="app.tasks.follow_ups.process_scheduled_follow_ups")
def process_scheduled_follow_ups():
    """
    Celery Beat task — runs every 30 minutes.
    Finds all follow-up tasks whose scheduled_at <= now and sends them.
    """
    async def _process():
        from app.core.database import async_session_factory
        from app.automation.follow_ups import FollowUpService

        async with async_session_factory() as session:
            service = FollowUpService(session)
            results = await service.process_due_tasks()
            await session.commit()
            return results

    results = _run_async(_process())
    if results:
        logger.info(f"Processed {len(results)} follow-up tasks")
    return {"processed": len(results) if results else 0}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ON-DEMAND: Enroll a lead in follow-up (after lead.created event)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@celery_app.task(name="app.tasks.follow_ups.enroll_lead_in_followup")
def enroll_lead_in_followup(lead_id: str, tenant_id: str):
    """
    Enroll a new lead in the default follow-up sequence.
    Called when a lead is created from any channel.
    """
    async def _enroll():
        from app.core.database import async_session_factory
        from app.automation.follow_ups import FollowUpService

        async with async_session_factory() as session:
            service = FollowUpService(session)
            tasks = await service.enroll_lead(
                lead_id=uuid.UUID(lead_id),
                tenant_id=uuid.UUID(tenant_id),
            )
            await session.commit()
            return len(tasks)

    count = _run_async(_enroll())
    logger.info(f"Lead {lead_id} enrolled — {count} follow-up tasks created")
    return {"lead_id": lead_id, "tasks_created": count}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ON-DEMAND: Generate starter plans for a lead
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@celery_app.task(name="app.tasks.follow_ups.generate_plans_for_lead")
def generate_plans_for_lead(lead_id: str, tenant_id: str):
    """
    Generate diet + workout starter pack for a lead.
    Called after AI has collected sufficient lead data.
    """
    async def _generate():
        from app.core.database import async_session_factory
        from app.services.plan_generator import PlanGenerator

        async with async_session_factory() as session:
            generator = PlanGenerator(session)
            result = await generator.generate_starter_pack(
                lead_id=uuid.UUID(lead_id),
                tenant_id=uuid.UUID(tenant_id),
            )
            await session.commit()
            return result

    result = _run_async(_generate())
    logger.info(f"Plans generated for lead {lead_id}: success={result.get('success')}")
    return result


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PERIODIC: Daily motivation messages (7 AM)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@celery_app.task(name="app.tasks.motivation.send_daily_motivation")
def send_daily_motivation():
    """
    Celery Beat task — runs daily at 7 AM.
    Sends motivation messages to all active members of all gyms.
    """
    async def _send():
        from app.core.database import async_session_factory
        from app.services.progress_motivation import MotivationService
        from app.models.tenant import Tenant
        from sqlalchemy import select

        async with async_session_factory() as session:
            # Get all active tenants
            result = await session.execute(
                select(Tenant).where(Tenant.is_active == True)
            )
            tenants = result.scalars().all()

            total_sent = 0
            service = MotivationService(session)

            for tenant in tenants:
                results = await service.send_daily_motivation(tenant.id)
                total_sent += len(results)

            await session.commit()
            return total_sent

    count = _run_async(_send())
    logger.info(f"Daily motivation: sent to {count} members")
    return {"members_messaged": count}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PERIODIC: Check inactive members for retention (9 AM)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@celery_app.task(name="app.tasks.retention.check_inactive_members")
def check_inactive_members():
    """
    Celery Beat task — runs daily at 9 AM.
    Checks for members who haven't checked in recently.
    Triggers re-engagement messages based on absence duration.

    Rules:
      4 days absent  → Friendly check-in message
      10 days absent → Special offer + trainer follow-up
      20 days absent → Alert gym owner for personal call
    """
    # TODO (Phase 3D): Full implementation with check-in tracking
    logger.info("Retention check: placeholder — will be implemented in Phase 3D")
    return {"status": "placeholder"}
