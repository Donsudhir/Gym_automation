"""
Automated Follow-Up System — nurture leads who don't convert immediately.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
THE PROBLEM THIS SOLVES
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Most gym leads DON'T convert on the first interaction:
  - 70% of leads need 2-5 follow-ups before they join
  - Manual follow-up is inconsistent and gets forgotten
  - Gym owners are too busy training to chase leads

Our system automates the entire follow-up journey:
  1. Lead captured → follow-up sequence auto-starts
  2. Day 1: Welcome message
  3. Day 3: Special offer reminder
  4. Day 7: "Still thinking? Here's a free trial"
  5. Day 14: Last chance message
  6. If lead replies at ANY point → AI chatbot takes over
  7. If lead books trial → sequence stops automatically

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
HOW IT WORKS TECHNICALLY
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  Event: lead.created
       │
       ▼
  FollowUpService.enroll_lead(lead_id, sequence_id)
       │
       ▼
  Creates FollowUpTask records for each step:
    Task 1: scheduled_at = now + 1 day
    Task 2: scheduled_at = now + 3 days
    Task 3: scheduled_at = now + 7 days
    Task 4: scheduled_at = now + 14 days
       │
       ▼
  Celery Beat (runs every 30 min):
    → finds tasks where scheduled_at <= now AND status = 'scheduled'
    → sends WhatsApp template message for each
    → marks task as 'sent'
       │
       ▼
  If lead replies → AI chatbot handles it
  If lead converts → all pending tasks cancelled

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import uuid
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.follow_up import FollowUpSequence, FollowUpTask
from app.models.lead import Lead
from app.models.tenant import Tenant

logger = logging.getLogger(__name__)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DEFAULT FOLLOW-UP TEMPLATES
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

DEFAULT_FOLLOW_UP_STEPS = [
    {
        "day": 1,
        "template": "welcome",
        "channel": "whatsapp",
        "message": (
            "Hey {name}! 👋 Thanks for checking out {gym_name}. "
            "We'd love to help you with your {goal} goal. "
            "Would you like to try a FREE trial session? Just reply 'yes'!"
        ),
    },
    {
        "day": 3,
        "template": "offer",
        "channel": "whatsapp",
        "message": (
            "Hi {name}! 🏋️ Quick reminder — we have a special offer this week "
            "at {gym_name}. Our trainers can create a personalized plan for your "
            "{goal} journey. Want to know more?"
        ),
    },
    {
        "day": 7,
        "template": "trial_reminder",
        "channel": "whatsapp",
        "message": (
            "Hey {name}, still thinking about joining {gym_name}? 🤔 "
            "No pressure at all! But our free trial offer is still open — "
            "come try a session with no commitment. When works for you?"
        ),
    },
    {
        "day": 14,
        "template": "last_chance",
        "channel": "whatsapp",
        "message": (
            "Hi {name} 😊 Just checking in one last time from {gym_name}. "
            "Your {goal} journey can start anytime — we're here when you're ready! "
            "Reply anytime and we'll help you get started. 💪"
        ),
    },
]


class FollowUpService:
    """
    Manages follow-up sequences for leads.

    💡 USAGE:
        service = FollowUpService(db_session)

        # Enroll a new lead in the default follow-up sequence
        await service.enroll_lead(lead_id, tenant_id)

        # Process all due tasks (called by Celery Beat)
        results = await service.process_due_tasks()

        # Cancel all tasks for a lead (e.g., when they convert)
        await service.cancel_for_lead(lead_id)
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_or_create_default_sequence(self, tenant_id: uuid.UUID) -> FollowUpSequence:
        """
        Get the default follow-up sequence for a tenant, or create one.

        Each gym gets ONE default sequence. They can customize the steps
        via the CRM dashboard later.
        """
        result = await self.db.execute(
            select(FollowUpSequence).where(
                FollowUpSequence.tenant_id == tenant_id,
                FollowUpSequence.name == "Default Follow-Up",
                FollowUpSequence.is_active == True,
            )
        )
        sequence = result.scalar_one_or_none()

        if sequence:
            return sequence

        # Create default sequence
        sequence = FollowUpSequence(
            tenant_id=tenant_id,
            name="Default Follow-Up",
            steps=DEFAULT_FOLLOW_UP_STEPS,
            is_active=True,
        )
        self.db.add(sequence)
        await self.db.flush()
        logger.info(f"Created default follow-up sequence for tenant {tenant_id}")
        return sequence

    async def enroll_lead(
        self,
        lead_id: uuid.UUID,
        tenant_id: uuid.UUID,
        sequence_id: Optional[uuid.UUID] = None,
    ) -> list[FollowUpTask]:
        """
        Enroll a lead in a follow-up sequence.

        Creates scheduled task records for each step in the sequence.
        These tasks will be picked up by the Celery Beat scheduler.

        Args:
            lead_id: The lead to enroll
            tenant_id: Which gym
            sequence_id: Specific sequence (default: auto-select)

        Returns:
            List of created FollowUpTask records

        Example:
            Tasks created for a lead enrolled on March 10:
              - Task 1: March 11 (Day 1 - welcome)
              - Task 2: March 13 (Day 3 - offer)
              - Task 3: March 17 (Day 7 - trial reminder)
              - Task 4: March 24 (Day 14 - last chance)
        """
        # Check if lead is already enrolled in an active sequence
        existing = await self.db.execute(
            select(FollowUpTask).where(
                FollowUpTask.lead_id == lead_id,
                FollowUpTask.status == "scheduled",
            )
        )
        if existing.scalars().first():
            logger.info(f"Lead {lead_id} already has active follow-up tasks")
            return []

        # Get or create sequence
        if sequence_id:
            result = await self.db.execute(
                select(FollowUpSequence).where(FollowUpSequence.id == sequence_id)
            )
            sequence = result.scalar_one_or_none()
        else:
            sequence = await self.get_or_create_default_sequence(tenant_id)

        if not sequence or not sequence.steps:
            logger.warning(f"No valid sequence found for tenant {tenant_id}")
            return []

        # Create a task for each step
        now = datetime.now(timezone.utc)
        tasks = []

        for i, step in enumerate(sequence.steps):
            day_offset = step.get("day", i + 1)
            scheduled_at = now + timedelta(days=day_offset)

            task = FollowUpTask(
                sequence_id=sequence.id,
                lead_id=lead_id,
                step_index=i,
                scheduled_at=scheduled_at,
                status="scheduled",
            )
            self.db.add(task)
            tasks.append(task)

        await self.db.flush()
        logger.info(
            f"Lead {lead_id} enrolled in '{sequence.name}' — "
            f"{len(tasks)} tasks scheduled"
        )
        return tasks

    async def process_due_tasks(self) -> list[dict]:
        """
        Find and process all follow-up tasks that are due.

        Called by Celery Beat every 30 minutes.

        Returns:
            List of dicts with task results:
            [{"task_id": ..., "lead_id": ..., "status": "sent"/"failed", "message": ...}]
        """
        now = datetime.now(timezone.utc)

        # Find all tasks that need sending
        result = await self.db.execute(
            select(FollowUpTask).where(
                FollowUpTask.scheduled_at <= now,
                FollowUpTask.status == "scheduled",
            ).limit(100)  # Process in batches
        )
        tasks = result.scalars().all()

        if not tasks:
            return []

        logger.info(f"Processing {len(tasks)} due follow-up tasks")
        results = []

        for task in tasks:
            try:
                result = await self._send_follow_up(task)
                results.append(result)
            except Exception as e:
                logger.error(f"Failed to process task {task.id}: {e}")
                results.append({
                    "task_id": str(task.id),
                    "lead_id": str(task.lead_id),
                    "status": "failed",
                    "error": str(e),
                })

        await self.db.flush()
        return results

    async def _send_follow_up(self, task: FollowUpTask) -> dict:
        """
        Send a single follow-up message for a task.

        Steps:
          1. Load the sequence to get the message template
          2. Load the lead to get their name, goal, phone
          3. Load the tenant for gym name
          4. Format the message with lead data
          5. Send via WhatsApp (or log if not configured)
          6. Update task status
        """
        # Load sequence
        seq_result = await self.db.execute(
            select(FollowUpSequence).where(FollowUpSequence.id == task.sequence_id)
        )
        sequence = seq_result.scalar_one_or_none()
        if not sequence:
            task.status = "cancelled"
            return {"task_id": str(task.id), "status": "cancelled", "reason": "sequence not found"}

        # Load lead
        lead_result = await self.db.execute(
            select(Lead).where(Lead.id == task.lead_id)
        )
        lead = lead_result.scalar_one_or_none()
        if not lead:
            task.status = "cancelled"
            return {"task_id": str(task.id), "status": "cancelled", "reason": "lead not found"}

        # Check if lead already converted — no need to follow up
        if lead.status in ("converted", "trial_booked", "trial_done"):
            task.status = "cancelled"
            return {"task_id": str(task.id), "status": "cancelled", "reason": f"lead already {lead.status}"}

        # Load tenant for gym name
        tenant_result = await self.db.execute(
            select(Tenant).where(Tenant.id == sequence.tenant_id)
        )
        tenant = tenant_result.scalar_one_or_none()

        # Get the step template
        steps = sequence.steps or []
        if task.step_index >= len(steps):
            task.status = "cancelled"
            return {"task_id": str(task.id), "status": "cancelled", "reason": "step index out of range"}

        step = steps[task.step_index]
        message_template = step.get("message", "")

        # Format message with lead data
        lead_data = lead.data or {}
        message = message_template.format(
            name=lead.name or "there",
            gym_name=tenant.name if tenant else "the gym",
            goal=lead_data.get("goal", "fitness"),
            phone=lead.phone or "",
        )

        # Send via WhatsApp (or log for now)
        if lead.phone:
            # TODO: Call actual WhatsApp send function
            # from app.channels.whatsapp import _send_whatsapp_message
            logger.info(
                f"FOLLOW-UP [{step.get('template')}] to {lead.phone}: {message[:80]}..."
            )

        # Update task
        task.status = "sent"
        task.sent_at = datetime.now(timezone.utc)

        return {
            "task_id": str(task.id),
            "lead_id": str(task.lead_id),
            "lead_name": lead.name,
            "lead_phone": lead.phone,
            "step": step.get("template", f"step_{task.step_index}"),
            "status": "sent",
            "message_preview": message[:100],
        }

    async def cancel_for_lead(self, lead_id: uuid.UUID) -> int:
        """
        Cancel all pending follow-up tasks for a lead.

        Called when:
          - Lead books a trial
          - Lead converts to member
          - Lead explicitly opts out

        Returns:
            Number of tasks cancelled
        """
        result = await self.db.execute(
            update(FollowUpTask)
            .where(
                FollowUpTask.lead_id == lead_id,
                FollowUpTask.status == "scheduled",
            )
            .values(status="cancelled")
        )
        count = result.rowcount
        if count > 0:
            logger.info(f"Cancelled {count} follow-up tasks for lead {lead_id}")
        return count

    async def get_lead_tasks(self, lead_id: uuid.UUID) -> list[FollowUpTask]:
        """Get all follow-up tasks for a specific lead."""
        result = await self.db.execute(
            select(FollowUpTask)
            .where(FollowUpTask.lead_id == lead_id)
            .order_by(FollowUpTask.scheduled_at)
        )
        return list(result.scalars().all())

    async def get_pending_stats(self, tenant_id: uuid.UUID) -> dict:
        """
        Get follow-up statistics for dashboard.

        Returns:
            {
                "total_scheduled": 15,
                "sent_today": 3,
                "total_sent": 45,
                "total_cancelled": 12,
            }
        """
        from sqlalchemy import func, and_

        today_start = datetime.now(timezone.utc).replace(
            hour=0, minute=0, second=0, microsecond=0
        )

        # We need to join with sequences to filter by tenant
        base_query = (
            select(func.count(FollowUpTask.id))
            .join(FollowUpSequence, FollowUpTask.sequence_id == FollowUpSequence.id)
            .where(FollowUpSequence.tenant_id == tenant_id)
        )

        scheduled = await self.db.execute(
            base_query.where(FollowUpTask.status == "scheduled")
        )
        sent_today = await self.db.execute(
            base_query.where(
                FollowUpTask.status == "sent",
                FollowUpTask.sent_at >= today_start,
            )
        )
        total_sent = await self.db.execute(
            base_query.where(FollowUpTask.status == "sent")
        )
        cancelled = await self.db.execute(
            base_query.where(FollowUpTask.status == "cancelled")
        )

        return {
            "total_scheduled": scheduled.scalar() or 0,
            "sent_today": sent_today.scalar() or 0,
            "total_sent": total_sent.scalar() or 0,
            "total_cancelled": cancelled.scalar() or 0,
        }
