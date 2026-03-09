"""
Pydantic schemas for Leads.
"""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class LeadCreate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    source: str = Field(default="whatsapp")
    data: Optional[dict] = None
    utm_source: Optional[str] = None
    utm_campaign: Optional[str] = None
    utm_medium: Optional[str] = None


class LeadResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    source: str
    status: str
    data: Optional[dict] = None
    utm_source: Optional[str] = None
    utm_campaign: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class LeadUpdate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    status: Optional[str] = None
    data: Optional[dict] = None
    assigned_trainer_id: Optional[uuid.UUID] = None


class LeadListResponse(BaseModel):
    leads: list[LeadResponse]
    total: int
    page: int
    per_page: int
