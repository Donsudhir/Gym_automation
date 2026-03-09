"""
Member model — a lead who has converted and joined the gym.

💡 LEARNING: Leads and Members are separate tables because:
   - Not every lead becomes a member
   - Members have different data (plan, start date, payments)
   - We link them via lead_id to preserve the full journey
"""

import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import Date, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class Member(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "members"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Link to original lead record
    lead_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("leads.id"), nullable=True
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255))

    # Membership details
    plan: Mapped[str] = mapped_column(String(100), default="basic")
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[Optional[date]] = mapped_column(Date)

    # Status: active | expired | frozen | cancelled
    status: Mapped[str] = mapped_column(String(50), default="active", index=True)

    # Unique referral code for this member
    referral_code: Mapped[Optional[str]] = mapped_column(
        String(20), unique=True, index=True
    )

    # Flexible member data (goals, health info, etc.)
    data: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)

    # ── Relationships ──
    tenant = relationship("Tenant", back_populates="members")
    progress_logs = relationship("ProgressLog", back_populates="member", lazy="selectin")

    def __repr__(self):
        return f"<Member {self.name} ({self.plan} - {self.status})>"
