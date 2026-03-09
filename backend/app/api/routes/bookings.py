"""
Booking routes — trial sessions and regular bookings.
"""

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.events import Events, emit_event
from app.api.deps import get_current_tenant
from app.models.booking import Booking
from app.models.tenant import Tenant
from app.schemas.booking import BookingCreate, BookingResponse, BookingUpdate

router = APIRouter(prefix="/bookings", tags=["Bookings"])


@router.post("/", response_model=BookingResponse, status_code=201)
async def create_booking(
    payload: BookingCreate,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """
    Create a new booking (trial session or regular session).
    Called by: AI chatbot, dashboard, booking form.
    """
    booking = Booking(
        tenant_id=tenant.id,
        **payload.model_dump(),
    )
    db.add(booking)
    await db.flush()

    await emit_event(Events.BOOKING_CREATED, {
        "booking_id": str(booking.id),
        "tenant_id": str(tenant.id),
        "lead_id": str(booking.lead_id) if booking.lead_id else None,
    })

    return BookingResponse.model_validate(booking)


@router.get("/", response_model=list[BookingResponse])
async def list_bookings(
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
    status_filter: Optional[str] = Query(None, alias="status"),
):
    """List bookings for this gym."""
    query = select(Booking).where(Booking.tenant_id == tenant.id)
    if status_filter:
        query = query.where(Booking.status == status_filter)
    query = query.order_by(Booking.scheduled_at.desc())

    result = await db.execute(query)
    bookings = result.scalars().all()
    return [BookingResponse.model_validate(b) for b in bookings]


@router.patch("/{booking_id}", response_model=BookingResponse)
async def update_booking(
    booking_id: uuid.UUID,
    payload: BookingUpdate,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Update booking status (confirm, complete, cancel)."""
    result = await db.execute(
        select(Booking).where(
            Booking.id == booking_id, Booking.tenant_id == tenant.id
        )
    )
    booking = result.scalar_one_or_none()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    old_status = booking.status
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(booking, field, value)

    await db.flush()

    if old_status != booking.status and booking.status == "cancelled":
        await emit_event(Events.BOOKING_CANCELLED, {
            "booking_id": str(booking.id),
            "tenant_id": str(tenant.id),
        })

    return BookingResponse.model_validate(booking)
