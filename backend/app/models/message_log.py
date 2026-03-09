"""
Message Log — records every outgoing message across all channels.

💡 LEARNING: Why a separate message log when conversations already store messages?
   - Conversations store the AI context (what's needed for chatbot brain)
   - Message log tracks DELIVERY — was it sent? Did WhatsApp accept it?
   - Useful for: analytics, debugging, billing (count messages per client)
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class MessageLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "messages_log"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Who received this message?
    recipient_phone: Mapped[Optional[str]] = mapped_column(String(20))
    recipient_email: Mapped[Optional[str]] = mapped_column(String(255))

    # Channel: whatsapp | instagram | sms | email | voice
    channel: Mapped[str] = mapped_column(String(50), nullable=False)

    # Direction: inbound | outbound
    direction: Mapped[str] = mapped_column(String(20), default="outbound")

    # Message content
    content: Mapped[str] = mapped_column(Text, nullable=False)

    # Template name if using a pre-approved template
    template_name: Mapped[Optional[str]] = mapped_column(String(100))

    # Delivery status: queued | sent | delivered | read | failed
    delivery_status: Mapped[str] = mapped_column(String(50), default="queued")

    # External message ID from WhatsApp/Twilio for tracking
    external_message_id: Mapped[Optional[str]] = mapped_column(String(255))

    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    def __repr__(self):
        return f"<MessageLog {self.channel} to {self.recipient_phone} ({self.delivery_status})>"
