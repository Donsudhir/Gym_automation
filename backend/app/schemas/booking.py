"""
Pydantic schemas for Bookings.
"""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class BookingCreate(BaseModel):
    lead_id: Optional[uuid.UUID] = None
    trainer_id: Optional[uuid.UUID] = None
    booking_type: str = Field(default="trial")
    scheduled_at: datetime
    duration_minutes: int = Field(default=60, ge=15, le=480)
    notes: Optional[str] = None


class BookingResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    lead_id: Optional[uuid.UUID] = None
    trainer_id: Optional[uuid.UUID] = None
    booking_type: str
    scheduled_at: datetime
    duration_minutes: int
    status: str
    notes: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class BookingUpdate(BaseModel):
    scheduled_at: Optional[datetime] = None
    trainer_id: Optional[uuid.UUID] = None
    status: Optional[str] = None
    notes: Optional[str] = None
