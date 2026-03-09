"""
Follow-up models — sequences and tasks for automated lead nurturing.
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class FollowUpSequence(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    A sequence of follow-up messages.

    steps JSONB:
    [
        {"day": 1, "template": "welcome", "channel": "whatsapp"},
        {"day": 3, "template": "offer", "channel": "whatsapp"},
        {"day": 7, "template": "reminder", "channel": "whatsapp"},
        {"day": 14, "template": "last_chance", "channel": "whatsapp"}
    ]
    """

    __tablename__ = "follow_up_sequences"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    steps: Mapped[list] = mapped_column(JSONB, default=list)
    is_active: Mapped[bool] = mapped_column(default=True)


class FollowUpTask(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Individual follow-up task for a specific lead.
    Created when a lead enters a follow-up sequence.
    """

    __tablename__ = "follow_up_tasks"

    sequence_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("follow_up_sequences.id", ondelete="CASCADE"),
        nullable=False,
    )

    lead_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("leads.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    step_index: Mapped[int] = mapped_column(Integer, default=0)

    scheduled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    # Status: scheduled | sent | replied | cancelled | expired
    status: Mapped[str] = mapped_column(String(50), default="scheduled", index=True)
