"""
Tenant model — each gym is a "tenant" in our multi-tenant system.

💡 LEARNING: Multi-tenancy means ONE codebase + ONE database serves
   ALL gym clients. We isolate data using a tenant_id column on
   every table. This is the simplest and cheapest approach (vs.
   separate databases per client which is complex and expensive).

   The tenant table stores gym-specific config as JSONB — this means
   we can add new settings without migration changes.
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class Tenant(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Each row = one gym client.

    The `settings` JSONB field stores gym-specific config:
    {
        "timings": "6 AM - 10 PM",
        "plans": [
            {"name": "Basic", "price": 1500, "duration": "1 month"},
            {"name": "Premium", "price": 3500, "duration": "3 months"}
        ],
        "trainers_info": "We have 5 certified trainers...",
        "welcome_message": "Hey! Welcome to FitZone Gym 💪",
        "follow_up_enabled": true,
        "voice_ai_enabled": false,
        "chatbot_prompt_override": null
    }
    """

    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False, index=True
    )
    email: Mapped[Optional[str]] = mapped_column(String(255))
    phone: Mapped[Optional[str]] = mapped_column(String(20))
    address: Mapped[Optional[str]] = mapped_column(Text)
    city: Mapped[Optional[str]] = mapped_column(String(100))

    # Subscription plan: basic / growth / premium
    plan: Mapped[str] = mapped_column(String(50), default="basic")

    # Flexible gym-specific settings (see docstring above)
    settings: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)

    # WhatsApp config for this gym
    whatsapp_phone_id: Mapped[Optional[str]] = mapped_column(String(50))
    whatsapp_token: Mapped[Optional[str]] = mapped_column(Text)

    # Instagram config
    instagram_page_id: Mapped[Optional[str]] = mapped_column(String(50))

    # Google Calendar
    google_calendar_refresh_token: Mapped[Optional[str]] = mapped_column(Text)

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    # ── Relationships ──
    users = relationship("User", back_populates="tenant", lazy="selectin")
    leads = relationship("Lead", back_populates="tenant", lazy="selectin")
    members = relationship("Member", back_populates="tenant", lazy="selectin")
    trainers = relationship("Trainer", back_populates="tenant", lazy="selectin")

    def __repr__(self):
        return f"<Tenant {self.name} ({self.slug})>"
