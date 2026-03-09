"""
Lead model — anyone who shows interest in the gym.

💡 LEARNING: A "lead" is a potential customer. They come from:
   - WhatsApp messages
   - Instagram DMs
   - Website chat
   - Landing page forms
   - Walk-in QR codes

   The lead pipeline: new → contacted → trial_booked → trial_done → converted → member
   If they don't convert: → follow_up → lost

   The `data` JSONB field stores flexible info the AI extracts:
   {"age": 25, "goal": "weight loss", "weight": 80, "preferred_time": "morning"}
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class Lead(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "leads"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Basic info (collected by AI chatbot or form)
    name: Mapped[Optional[str]] = mapped_column(String(255))
    phone: Mapped[Optional[str]] = mapped_column(String(20), index=True)
    email: Mapped[Optional[str]] = mapped_column(String(255))

    # Where did this lead come from?
    source: Mapped[str] = mapped_column(
        String(50), default="whatsapp"
    )  # whatsapp | instagram | website | google_ads | walk_in | referral

    # Pipeline status
    status: Mapped[str] = mapped_column(
        String(50), default="new", index=True
    )  # new | contacted | trial_booked | trial_done | converted | follow_up | lost

    # Flexible data extracted by AI
    data: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)

    # UTM tracking for ads
    utm_source: Mapped[Optional[str]] = mapped_column(String(100))
    utm_campaign: Mapped[Optional[str]] = mapped_column(String(100))
    utm_medium: Mapped[Optional[str]] = mapped_column(String(100))

    # Referral tracking (no FK constraint to avoid circular dependency with members)
    referrer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )

    # Assigned trainer
    assigned_trainer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("trainers.id"), nullable=True
    )

    # ── Relationships ──
    tenant = relationship("Tenant", back_populates="leads")
    conversations = relationship("Conversation", back_populates="lead", lazy="selectin")
    bookings = relationship("Booking", back_populates="lead", lazy="selectin")

    def __repr__(self):
        return f"<Lead {self.name} ({self.status}) via {self.source}>"
