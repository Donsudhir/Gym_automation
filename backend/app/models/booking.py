"""
Booking model — trial sessions and regular bookings.
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class Booking(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "bookings"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    lead_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("leads.id"), nullable=True
    )

    trainer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("trainers.id"), nullable=True
    )

    # Booking type: trial | session | consultation
    booking_type: Mapped[str] = mapped_column(String(50), default="trial")

    # When is the session?
    scheduled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    # Duration in minutes
    duration_minutes: Mapped[int] = mapped_column(default=60)

    # Status: pending | confirmed | completed | cancelled | no_show
    status: Mapped[str] = mapped_column(String(50), default="pending", index=True)

    # Google Calendar event ID (for updating/cancelling)
    google_event_id: Mapped[Optional[str]] = mapped_column(String(255))

    notes: Mapped[Optional[str]] = mapped_column(Text)

    # ── Relationships ──
    lead = relationship("Lead", back_populates="bookings")
    trainer = relationship("Trainer", back_populates="bookings")

    def __repr__(self):
        return f"<Booking {self.booking_type} at {self.scheduled_at} ({self.status})>"
