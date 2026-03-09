"""
Automation model — configurable automation rules per gym.
"""

import uuid
from typing import Optional

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class Automation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Configurable automation rules.

    Example automation:
    {
        "type": "follow_up",
        "trigger": "lead.created",
        "actions": [
            {"day": 1, "action": "send_whatsapp", "template": "welcome"},
            {"day": 3, "action": "send_whatsapp", "template": "offer"},
            {"day": 7, "action": "send_whatsapp", "template": "reminder"}
        ]
    }
    """

    __tablename__ = "automations"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)

    # Type: follow_up | retention | referral_reward | review_request | broadcast
    type: Mapped[str] = mapped_column(String(50), nullable=False)

    # Event that triggers this automation
    trigger: Mapped[str] = mapped_column(String(100), nullable=False)

    # What to do when triggered
    actions: Mapped[list] = mapped_column(JSONB, default=list)

    description: Mapped[Optional[str]] = mapped_column(Text)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    def __repr__(self):
        return f"<Automation {self.name} ({self.type}) active={self.is_active}>"
