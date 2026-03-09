"""
User model — gym owners, trainers, and platform admins.

💡 LEARNING: Role-Based Access Control (RBAC)
   - super_admin: You (platform owner). Can see all tenants.
   - gym_owner: Owns one gym. Sees only their tenant's data.
   - trainer: Works at a gym. Limited dashboard access.

   The tenant_id links each user to their gym. Super admins
   have tenant_id = None (they're above any single gym).
"""

import uuid
from typing import Optional

from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class User(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "users"

    # Which gym does this user belong to? (None for super_admin)
    tenant_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    email: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(20))

    # Role: super_admin | gym_owner | trainer
    role: Mapped[str] = mapped_column(
        String(50), nullable=False, default="gym_owner"
    )

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    # ── Relationships ──
    tenant = relationship("Tenant", back_populates="users")

    def __repr__(self):
        return f"<User {self.email} ({self.role})>"

    @property
    def is_super_admin(self) -> bool:
        return self.role == "super_admin"

    @property
    def is_gym_owner(self) -> bool:
        return self.role == "gym_owner"
