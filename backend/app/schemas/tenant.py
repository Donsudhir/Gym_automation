"""
Pydantic schemas for Tenants (gyms).
"""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class TenantCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    slug: str = Field(..., min_length=2, max_length=100, pattern="^[a-z0-9-]+$")
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    plan: str = Field(default="basic", pattern="^(basic|growth|premium)$")
    settings: Optional[dict] = None


class TenantResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    plan: str
    settings: Optional[dict] = None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TenantUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    plan: Optional[str] = None
    settings: Optional[dict] = None
    whatsapp_phone_id: Optional[str] = None
    whatsapp_token: Optional[str] = None
    instagram_page_id: Optional[str] = None
    is_active: Optional[bool] = None
