"""
Pydantic schemas for Auth — request/response validation.

💡 LEARNING: Pydantic schemas are SEPARATE from SQLAlchemy models because:
   - Models define DB structure (what's stored)
   - Schemas define API contracts (what clients send/receive)
   - You never want to expose password_hash in a response!
   - Different endpoints need different fields (create vs. update vs. response)
"""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


# ━━━━━━━━━━ Auth Schemas ━━━━━━━━━━

class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserResponse"


# ━━━━━━━━━━ User Schemas ━━━━━━━━━━

class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6)
    full_name: str = Field(..., min_length=2, max_length=255)
    phone: Optional[str] = None
    role: str = Field(default="gym_owner", pattern="^(super_admin|gym_owner|trainer)$")
    tenant_id: Optional[uuid.UUID] = None


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    phone: Optional[str] = None
    role: str
    tenant_id: Optional[uuid.UUID] = None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    is_active: Optional[bool] = None
