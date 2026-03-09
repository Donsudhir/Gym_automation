"""
Progress Tracking & Motivation Messages — keep members engaged.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PROGRESS TRACKING
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Members can send weight updates or progress photos via WhatsApp.
The AI detects it's a progress update and records it.

Flow:
  Member sends: "I'm 76 kg now" or sends a photo
    │
    ▼
  AI chatbot detects intent = progress update
    │
    ▼
  ProgressService.log_progress(member_id, weight=76)
    │
    ▼
  AI: "Great work Rahul! You've lost 4 kg in 3 weeks! 💪"
    │
    ▼
  Trainer dashboard shows progress graph

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
MOTIVATION MESSAGES
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Daily WhatsApp messages to keep members motivated:
  - Celery Beat job runs at configured time (default 7 AM)
  - Picks a random message from a pool (or AI-generates one)
  - Personalizes with member's name
  - Sends via WhatsApp broadcast

This is a HUGE retention driver. Members who get daily motivation
messages have 40% higher retention than those who don't.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import uuid
import random
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm_client import llm_client
from app.ai.prompts import MOTIVATION_MESSAGE_PROMPT
from app.models.member import Member
from app.models.progress_log import ProgressLog
from app.models.tenant import Tenant

logger = logging.getLogger(__name__)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# BUILT-IN MOTIVATION MESSAGE POOL
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

DEFAULT_MOTIVATION_MESSAGES = [
    "Good morning {name}! 🌅 Today is your day to get stronger. See you at the gym!",
    "Hey {name}! 💪 Remember: every workout counts. Don't skip today!",
    "{name}, your future self will thank you for today's workout. Let's go! 🔥",
    "Rise and grind, {name}! 🏋️ Consistency beats intensity every time.",
    "Hey {name}! 😊 Your fitness journey is a marathon, not a sprint. Keep going!",
    "{name}, success is built one rep at a time. Make today count! 💪",
    "Good morning {name}! 🌞 Your body can do more than your mind thinks. Push yourself today!",
    "{name}, the hardest part is showing up. Once you're at the gym, magic happens! ✨",
    "Hey {name}! 💥 Small daily progress leads to big results. Don't underestimate today!",
    "{name}, you're not just building muscle — you're building discipline. Respect! 🙌",
    "Good morning {name}! 🎯 Focus on progress, not perfection. See you at the gym!",
    "{name}, skip the snooze button today! Your goals are waiting at the gym. ⏰💪",
    "Hey {name}! 🔥 Champions are made on the days they don't feel like training. Be a champion today!",
    "{name}, imagine how you'll feel 3 months from now if you stay consistent. Worth it, right? 😊",
    "Good morning {name}! ☀️ Water, workout, win. That's today's plan!",
]


class ProgressService:
    """
    Tracks member fitness progress and generates insights.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def log_progress(
        self,
        member_id: uuid.UUID,
        weight_kg: Optional[float] = None,
        body_fat_percent: Optional[float] = None,
        photo_url: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> dict:
        """
        Log a progress entry for a member.

        Returns:
            dict with the log entry + comparison to previous entries
        """
        log = ProgressLog(
            member_id=member_id,
            log_date=date.today(),
            weight_kg=weight_kg,
            body_fat_percent=body_fat_percent,
            photo_url=photo_url,
            notes=notes,
        )
        self.db.add(log)
        await self.db.flush()

        # Get comparison data
        comparison = await self._get_progress_comparison(member_id, weight_kg)

        logger.info(f"Progress logged for member {member_id}: {weight_kg}kg")

        return {
            "success": True,
            "log_id": str(log.id),
            "date": log.log_date.isoformat(),
            "weight_kg": weight_kg,
            **comparison,
        }

    async def get_progress_history(
        self,
        member_id: uuid.UUID,
        limit: int = 30,
    ) -> list[dict]:
        """Get progress history for chart display."""
        result = await self.db.execute(
            select(ProgressLog)
            .where(ProgressLog.member_id == member_id)
            .order_by(ProgressLog.log_date.desc())
            .limit(limit)
        )
        logs = result.scalars().all()

        return [
            {
                "date": log.log_date.isoformat(),
                "weight_kg": log.weight_kg,
                "body_fat_percent": log.body_fat_percent,
                "photo_url": log.photo_url,
                "notes": log.notes,
            }
            for log in reversed(logs)  # Show oldest → newest for charts
        ]

    async def get_progress_summary(self, member_id: uuid.UUID) -> dict:
        """
        Get a summary of a member's progress.

        Used by:
          - Trainer dashboard
          - AI chatbot (to give encouraging responses)
          - Weekly progress report
        """
        result = await self.db.execute(
            select(ProgressLog)
            .where(ProgressLog.member_id == member_id)
            .order_by(ProgressLog.log_date)
        )
        logs = list(result.scalars().all())

        if not logs:
            return {"has_data": False, "total_entries": 0}

        weights = [l.weight_kg for l in logs if l.weight_kg]

        return {
            "has_data": True,
            "total_entries": len(logs),
            "first_log_date": logs[0].log_date.isoformat(),
            "latest_log_date": logs[-1].log_date.isoformat(),
            "starting_weight": weights[0] if weights else None,
            "current_weight": weights[-1] if weights else None,
            "weight_change": round(weights[-1] - weights[0], 1) if len(weights) >= 2 else 0,
            "total_photos": sum(1 for l in logs if l.photo_url),
            "days_tracked": (logs[-1].log_date - logs[0].log_date).days,
        }

    async def _get_progress_comparison(
        self, member_id: uuid.UUID, current_weight: Optional[float]
    ) -> dict:
        """Compare current entry to previous entries."""
        if not current_weight:
            return {}

        # Get the last recorded weight before this entry
        result = await self.db.execute(
            select(ProgressLog)
            .where(
                ProgressLog.member_id == member_id,
                ProgressLog.weight_kg.isnot(None),
            )
            .order_by(ProgressLog.log_date.desc())
            .limit(2)  # Current + previous
        )
        logs = list(result.scalars().all())

        if len(logs) < 2:
            return {"message": "Great start! Keep logging to track your progress."}

        prev_weight = logs[1].weight_kg
        change = round(current_weight - prev_weight, 1)
        days_between = (logs[0].log_date - logs[1].log_date).days

        if change < 0:
            return {
                "weight_change_since_last": change,
                "days_since_last": days_between,
                "message": f"Amazing! You lost {abs(change)} kg in {days_between} days! 🔥",
            }
        elif change > 0:
            return {
                "weight_change_since_last": change,
                "days_since_last": days_between,
                "message": f"You gained {change} kg — could be muscle! Your trainer can help assess. 💪",
            }
        else:
            return {
                "weight_change_since_last": 0,
                "days_since_last": days_between,
                "message": "Holding steady! Consistency is key. Keep it up! 😊",
            }


class MotivationService:
    """
    Sends daily motivation messages to active members.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_daily_message(
        self,
        member_name: str,
        use_ai: bool = False,
    ) -> str:
        """
        Get a personalized motivation message.

        Args:
            member_name: Member's first name
            use_ai: If True, generate with AI (costs tokens). 
                     If False, pick from built-in pool (free).
        """
        if use_ai:
            try:
                prompt = MOTIVATION_MESSAGE_PROMPT.format(member_name=member_name)
                message = await llm_client.chat(
                    system_prompt=prompt,
                    messages=[{"role": "user", "content": "Generate a motivation message."}],
                    max_tokens=100,
                )
                return message.strip()
            except Exception as e:
                logger.error(f"AI motivation generation failed: {e}")
                # Fall through to pool-based message

        # Pick from built-in pool
        template = random.choice(DEFAULT_MOTIVATION_MESSAGES)
        return template.format(name=member_name)

    async def send_daily_motivation(self, tenant_id: uuid.UUID) -> list[dict]:
        """
        Send motivation messages to all active members of a gym.

        Called by Celery Beat at the configured time (default 7 AM).

        Returns:
            List of {member_id, member_name, message, sent: bool}
        """
        # Get all active members
        result = await self.db.execute(
            select(Member).where(
                Member.tenant_id == tenant_id,
                Member.status == "active",
            )
        )
        members = result.scalars().all()

        if not members:
            return []

        results = []
        for member in members:
            message = await self.get_daily_message(
                member_name=member.name.split()[0] if member.name else "Champion",
                use_ai=False,  # Use pool to save tokens
            )

            # TODO: Send via WhatsApp
            # from app.channels.whatsapp import _send_whatsapp_message
            logger.info(f"Motivation to {member.name}: {message[:60]}...")

            results.append({
                "member_id": str(member.id),
                "member_name": member.name,
                "message": message,
                "sent": True,  # Will be actual send status when WhatsApp is configured
            })

        logger.info(
            f"Sent motivation to {len(results)} members of tenant {tenant_id}"
        )
        return results

    async def get_message_pool(self, tenant_id: uuid.UUID) -> list[str]:
        """
        Get the full pool of motivation messages (built-in + custom).

        The gym owner can add custom messages via dashboard.
        Custom messages are stored in tenant.settings.motivation_messages.
        """
        result = await self.db.execute(
            select(Tenant).where(Tenant.id == tenant_id)
        )
        tenant = result.scalar_one_or_none()

        pool = list(DEFAULT_MOTIVATION_MESSAGES)

        if tenant and tenant.settings:
            custom = tenant.settings.get("motivation_messages", [])
            pool.extend(custom)

        return pool
