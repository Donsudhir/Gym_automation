"""
Smart Trial Booking Service — schedule trials with trainer availability.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
HOW BOOKING WORKS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

When the AI chatbot calls book_trial(), it passes a preferred date/time.
This service:
  1. Parses the natural language date ("tomorrow", "Monday", "March 15")
  2. Finds available trainers at that time (from trainer.schedule JSONB)
  3. Creates a Booking record
  4. (Phase 2B+) Creates a Google Calendar event  
  5. Schedules reminders (24h before + 2h before)
  6. Returns confirmation details

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TRAINER AVAILABILITY FORMAT (stored in trainer.schedule JSONB)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

{
    "monday":    [{"start": "06:00", "end": "10:00"}, {"start": "17:00", "end": "21:00"}],
    "tuesday":   [{"start": "06:00", "end": "10:00"}, {"start": "17:00", "end": "21:00"}],
    "wednesday": [{"start": "06:00", "end": "14:00"}],
    ...
}

Each slot means the trainer is AVAILABLE during that window.
A 1-hour trial can be booked anywhere within an available slot
that doesn't conflict with an existing booking.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import uuid
import logging
from datetime import datetime, date, time, timedelta, timezone
from typing import Optional

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.booking import Booking
from app.models.trainer import Trainer
from app.models.lead import Lead
from app.models.tenant import Tenant
from app.core.events import Events, emit_event

logger = logging.getLogger(__name__)

# Map natural language day names to Python weekday numbers
DAY_NAMES = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
    "mon": 0, "tue": 1, "wed": 2, "thu": 3,
    "fri": 4, "sat": 5, "sun": 6,
}

# Map time-of-day words to actual times
TIME_SLOTS = {
    "early morning": time(6, 0),
    "morning": time(8, 0),
    "late morning": time(10, 0),
    "afternoon": time(14, 0),
    "evening": time(18, 0),
    "late evening": time(20, 0),
}


class BookingService:
    """
    Manages trial session bookings with smart scheduling.

    Usage:
        service = BookingService(db)
        booking = await service.book_trial(
            tenant_id=tenant.id,
            lead_id=lead.id,
            preferred_date="tomorrow",
            preferred_time="morning",
        )
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def book_trial(
        self,
        tenant_id: uuid.UUID,
        lead_id: uuid.UUID,
        preferred_date: str = "tomorrow",
        preferred_time: str = "morning",
        trainer_id: Optional[uuid.UUID] = None,
        notes: str = "",
    ) -> dict:
        """
        Book a trial session.

        Args:
            tenant_id: Which gym
            lead_id: Who's booking
            preferred_date: Natural language ("tomorrow", "Monday", "2026-03-15")
            preferred_time: Natural language ("morning", "6 PM", "18:00")
            trainer_id: Specific trainer (optional — auto-assign if None)
            notes: Any special requirements

        Returns:
            dict with booking details or error
        """
        # Parse the date
        booking_date = self._parse_date(preferred_date)
        if not booking_date:
            booking_date = date.today() + timedelta(days=1)  # Default to tomorrow

        # Parse the time
        booking_time = self._parse_time(preferred_time)
        if not booking_time:
            booking_time = time(9, 0)  # Default to 9 AM

        # Combine into datetime
        booking_datetime = datetime.combine(
            booking_date, booking_time, tzinfo=timezone.utc
        )

        # Find available trainer if not specified
        assigned_trainer = None
        if trainer_id:
            result = await self.db.execute(
                select(Trainer).where(
                    Trainer.id == trainer_id,
                    Trainer.tenant_id == tenant_id,
                    Trainer.is_active == True,
                )
            )
            assigned_trainer = result.scalar_one_or_none()
        else:
            assigned_trainer = await self._find_available_trainer(
                tenant_id, booking_date, booking_time
            )

        # Create the booking
        booking = Booking(
            tenant_id=tenant_id,
            lead_id=lead_id,
            trainer_id=assigned_trainer.id if assigned_trainer else None,
            booking_type="trial",
            scheduled_at=booking_datetime,
            duration_minutes=60,
            status="confirmed",
            notes=notes,
        )
        self.db.add(booking)

        # Update lead status
        lead_result = await self.db.execute(select(Lead).where(Lead.id == lead_id))
        lead = lead_result.scalar_one_or_none()
        if lead and lead.status in ("new", "contacted"):
            lead.status = "trial_booked"

        await self.db.flush()

        # Emit event for reminders
        await emit_event(Events.BOOKING_CREATED, {
            "booking_id": str(booking.id),
            "tenant_id": str(tenant_id),
            "lead_id": str(lead_id),
            "scheduled_at": booking_datetime.isoformat(),
        })

        logger.info(
            f"Trial booked: {booking.id} on {booking_date} at {booking_time} "
            f"with trainer {assigned_trainer.name if assigned_trainer else 'TBD'}"
        )

        return {
            "success": True,
            "booking_id": str(booking.id),
            "date": booking_date.isoformat(),
            "time": booking_time.strftime("%I:%M %p"),
            "trainer": assigned_trainer.name if assigned_trainer else "To be assigned",
            "status": "confirmed",
        }

    async def get_available_slots(
        self,
        tenant_id: uuid.UUID,
        target_date: date,
    ) -> list[dict]:
        """
        Get all available time slots for a given date.

        Used by:
          - AI chatbot (to suggest slots to the lead)
          - Dashboard (for manual booking)

        Returns list of:
            [{"time": "06:00", "trainer": "Coach Ravi", "trainer_id": "..."}]
        """
        # Get all active trainers for this gym
        result = await self.db.execute(
            select(Trainer).where(
                Trainer.tenant_id == tenant_id,
                Trainer.is_active == True,
            )
        )
        trainers = result.scalars().all()

        day_name = target_date.strftime("%A").lower()
        slots = []

        for trainer in trainers:
            schedule = trainer.schedule or {}
            day_schedule = schedule.get(day_name, [])

            for window in day_schedule:
                start = self._parse_time(window.get("start", "06:00"))
                end = self._parse_time(window.get("end", "22:00"))
                if not start or not end:
                    continue

                # Generate hourly slots within the window
                current = start
                while current < end:
                    # Check no existing booking conflicts
                    slot_dt = datetime.combine(target_date, current, tzinfo=timezone.utc)
                    is_free = await self._is_slot_free(trainer.id, slot_dt)
                    if is_free:
                        slots.append({
                            "time": current.strftime("%H:%M"),
                            "time_display": current.strftime("%I:%M %p"),
                            "trainer": trainer.name,
                            "trainer_id": str(trainer.id),
                        })
                    current = (
                        datetime.combine(date.today(), current) + timedelta(hours=1)
                    ).time()

        return sorted(slots, key=lambda s: s["time"])

    async def cancel_booking(self, booking_id: uuid.UUID, tenant_id: uuid.UUID) -> dict:
        """Cancel a booking."""
        result = await self.db.execute(
            select(Booking).where(
                Booking.id == booking_id,
                Booking.tenant_id == tenant_id,
            )
        )
        booking = result.scalar_one_or_none()
        if not booking:
            return {"success": False, "error": "Booking not found"}

        booking.status = "cancelled"
        await self.db.flush()

        await emit_event(Events.BOOKING_CANCELLED, {
            "booking_id": str(booking.id),
            "tenant_id": str(tenant_id),
        })

        return {"success": True, "message": "Booking cancelled"}

    async def get_upcoming_bookings(
        self, tenant_id: uuid.UUID, days_ahead: int = 7
    ) -> list[Booking]:
        """Get upcoming bookings for the next N days."""
        now = datetime.now(timezone.utc)
        end = now + timedelta(days=days_ahead)

        result = await self.db.execute(
            select(Booking).where(
                Booking.tenant_id == tenant_id,
                Booking.scheduled_at >= now,
                Booking.scheduled_at <= end,
                Booking.status.in_(["pending", "confirmed"]),
            ).order_by(Booking.scheduled_at)
        )
        return list(result.scalars().all())

    # ━━━━━━━━━━ Private Helpers ━━━━━━━━━━

    async def _find_available_trainer(
        self, tenant_id: uuid.UUID, target_date: date, target_time: time
    ) -> Optional[Trainer]:
        """Find the first available trainer for a given date/time."""
        result = await self.db.execute(
            select(Trainer).where(
                Trainer.tenant_id == tenant_id,
                Trainer.is_active == True,
            )
        )
        trainers = result.scalars().all()

        day_name = target_date.strftime("%A").lower()

        for trainer in trainers:
            schedule = trainer.schedule or {}
            day_schedule = schedule.get(day_name, [])

            for window in day_schedule:
                start = self._parse_time(window.get("start", ""))
                end = self._parse_time(window.get("end", ""))
                if start and end and start <= target_time < end:
                    slot_dt = datetime.combine(target_date, target_time, tzinfo=timezone.utc)
                    if await self._is_slot_free(trainer.id, slot_dt):
                        return trainer

        return None  # No trainer available — will be "To be assigned"

    async def _is_slot_free(self, trainer_id: uuid.UUID, slot_dt: datetime) -> bool:
        """Check if a trainer has no booking at a specific datetime."""
        slot_end = slot_dt + timedelta(hours=1)
        result = await self.db.execute(
            select(Booking).where(
                Booking.trainer_id == trainer_id,
                Booking.status.in_(["pending", "confirmed"]),
                Booking.scheduled_at < slot_end,
                Booking.scheduled_at >= slot_dt - timedelta(minutes=59),
            )
        )
        return result.scalar_one_or_none() is None

    def _parse_date(self, text: str) -> Optional[date]:
        """Parse natural language date to a Python date."""
        text = text.strip().lower()
        today = date.today()

        if text in ("today", "aaj"):
            return today
        if text in ("tomorrow", "kal", "tmrw"):
            return today + timedelta(days=1)
        if text in ("day after tomorrow", "parso"):
            return today + timedelta(days=2)

        # Check for day names ("monday", "saturday")
        for name, weekday in DAY_NAMES.items():
            if name in text:
                days_ahead = (weekday - today.weekday()) % 7
                if days_ahead == 0:
                    days_ahead = 7  # Next week
                return today + timedelta(days=days_ahead)

        # Try ISO format (2026-03-15)
        try:
            return date.fromisoformat(text)
        except ValueError:
            pass

        return None

    def _parse_time(self, text: str) -> Optional[time]:
        """Parse natural language time to a Python time."""
        if not text:
            return None
        text = text.strip().lower()

        # Check named slots
        for slot_name, slot_time in TIME_SLOTS.items():
            if slot_name in text:
                return slot_time

        # Parse "6 PM", "18:00", "6:30 PM" etc.
        import re

        # Match HH:MM format
        match = re.match(r"(\d{1,2}):(\d{2})", text)
        if match:
            h, m = int(match.group(1)), int(match.group(2))
            if "pm" in text and h < 12:
                h += 12
            if 0 <= h <= 23 and 0 <= m <= 59:
                return time(h, m)

        # Match "6 PM", "6pm", "6 am"
        match = re.match(r"(\d{1,2})\s*(am|pm)", text)
        if match:
            h = int(match.group(1))
            period = match.group(2)
            if period == "pm" and h < 12:
                h += 12
            if period == "am" and h == 12:
                h = 0
            if 0 <= h <= 23:
                return time(h, 0)

        return None
