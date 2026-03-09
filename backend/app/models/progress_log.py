"""
Progress Log — tracks member fitness progress over time.
"""

import uuid
from datetime import date
from typing import Optional

from sqlalchemy import Date, Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class ProgressLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "progress_logs"

    member_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("members.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    log_date: Mapped[date] = mapped_column(Date, nullable=False)

    weight_kg: Mapped[Optional[float]] = mapped_column(Float)
    body_fat_percent: Mapped[Optional[float]] = mapped_column(Float)
    photo_url: Mapped[Optional[str]] = mapped_column(String(500))
    notes: Mapped[Optional[str]] = mapped_column(Text)

    # ── Relationships ──
    member = relationship("Member", back_populates="progress_logs")

    def __repr__(self):
        return f"<ProgressLog member={self.member_id} date={self.log_date} weight={self.weight_kg}>"
