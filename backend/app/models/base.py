"""
Base model mixin — common columns every table needs.

💡 LEARNING: Instead of repeating id, created_at, updated_at on every
   model, we define them once in a mixin and inherit everywhere.
   This is the DRY principle — Don't Repeat Yourself.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column


class TimestampMixin:
    """Adds created_at and updated_at to any model."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class UUIDPrimaryKeyMixin:
    """
    Adds a UUID primary key instead of auto-increment integer.

    💡 WHY UUID?
       - Globally unique — safe across distributed systems
       - Can't guess IDs (security: no /api/leads/1, /api/leads/2 scraping)
       - Can generate IDs client-side before inserting
    """

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
