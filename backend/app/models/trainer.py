"""
Trainer model — trainers who work at a gym.
"""

import uuid
from typing import Optional

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class Trainer(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "trainers"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Also linked to a user account (for login)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(20))
    email: Mapped[Optional[str]] = mapped_column(String(255))
    specialization: Mapped[Optional[str]] = mapped_column(String(255))
    bio: Mapped[Optional[str]] = mapped_column(Text)

    # Weekly schedule as JSONB:
    # {"monday": [{"start": "06:00", "end": "10:00"}, {"start": "16:00", "end": "20:00"}], ...}
    schedule: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    # ── Relationships ──
    tenant = relationship("Tenant", back_populates="trainers")
    bookings = relationship("Booking", back_populates="trainer", lazy="selectin")

    def __repr__(self):
        return f"<Trainer {self.name} ({self.specialization})>"
