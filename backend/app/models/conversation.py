"""
Conversation model — stores chat history across all channels.

💡 LEARNING: We store messages as a JSONB array inside the conversation.
   This is simpler than a separate messages table for our use case because:
   - We always load the full conversation for context (LLM needs history)
   - JSONB arrays are fast for append operations
   - Less joins = faster queries

   Message format inside the JSONB array:
   [
     {"role": "user", "content": "Hi, what are your timings?", "timestamp": "..."},
     {"role": "assistant", "content": "Hey! We're open 6 AM...", "timestamp": "..."},
     {"role": "function", "name": "save_lead_info", "result": {...}, "timestamp": "..."}
   ]
"""

import uuid
from typing import Optional

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class Conversation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "conversations"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    lead_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("leads.id"), nullable=True, index=True
    )

    # Channel: whatsapp | instagram | webchat | voice
    channel: Mapped[str] = mapped_column(String(50), nullable=False)

    # External ID (e.g., WhatsApp phone number, Instagram user ID)
    external_id: Mapped[Optional[str]] = mapped_column(String(255), index=True)

    # Conversation state machine state
    state: Mapped[str] = mapped_column(String(50), default="GREETING")

    # Full message history as JSONB array
    messages: Mapped[list] = mapped_column(JSONB, default=list)

    # Is the conversation currently being handled by a human?
    is_human_takeover: Mapped[bool] = mapped_column(default=False)

    # ── Relationships ──
    lead = relationship("Lead", back_populates="conversations")

    def __repr__(self):
        return f"<Conversation {self.channel} lead={self.lead_id} state={self.state}>"
