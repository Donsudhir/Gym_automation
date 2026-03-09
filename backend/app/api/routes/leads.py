"""
Lead management routes — the core of lead capture + pipeline.

💡 LEARNING: Every route here automatically filters by tenant_id.
   A gym owner can ONLY see their own gym's leads. This is enforced
   by the get_current_tenant dependency — no way to bypass it.
"""

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.events import Events, emit_event
from app.api.deps import get_current_tenant, get_current_user
from app.models.lead import Lead
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.lead import LeadCreate, LeadListResponse, LeadResponse, LeadUpdate

router = APIRouter(prefix="/leads", tags=["Leads"])


@router.post("/", response_model=LeadResponse, status_code=201)
async def create_lead(
    payload: LeadCreate,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """
    Capture a new lead for this gym.
    Called by: chatbot, webhooks, forms, QR landing page.
    """
    lead = Lead(
        tenant_id=tenant.id,
        **payload.model_dump(),
    )
    db.add(lead)
    await db.flush()

    # 🔥 Emit event — follow-up system, notifications etc. will pick this up
    await emit_event(Events.LEAD_CREATED, {
        "lead_id": str(lead.id),
        "tenant_id": str(tenant.id),
        "source": lead.source,
    })

    return LeadResponse.model_validate(lead)


@router.get("/", response_model=LeadListResponse)
async def list_leads(
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
    status_filter: Optional[str] = Query(None, alias="status"),
    source: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
):
    """
    List leads with filtering + pagination.
    Used by the CRM dashboard.
    """
    query = select(Lead).where(Lead.tenant_id == tenant.id)

    # Apply filters
    if status_filter:
        query = query.where(Lead.status == status_filter)
    if source:
        query = query.where(Lead.source == source)
    if search:
        query = query.where(
            (Lead.name.ilike(f"%{search}%")) | (Lead.phone.ilike(f"%{search}%"))
        )

    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    # Paginate
    query = query.order_by(Lead.created_at.desc())
    query = query.offset((page - 1) * per_page).limit(per_page)
    result = await db.execute(query)
    leads = result.scalars().all()

    return LeadListResponse(
        leads=[LeadResponse.model_validate(l) for l in leads],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.get("/{lead_id}", response_model=LeadResponse)
async def get_lead(
    lead_id: uuid.UUID,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Get a single lead's details."""
    result = await db.execute(
        select(Lead).where(Lead.id == lead_id, Lead.tenant_id == tenant.id)
    )
    lead = result.scalar_one_or_none()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    return LeadResponse.model_validate(lead)


@router.patch("/{lead_id}", response_model=LeadResponse)
async def update_lead(
    lead_id: uuid.UUID,
    payload: LeadUpdate,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Update a lead (status, assigned trainer, etc.)."""
    result = await db.execute(
        select(Lead).where(Lead.id == lead_id, Lead.tenant_id == tenant.id)
    )
    lead = result.scalar_one_or_none()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    old_status = lead.status
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(lead, field, value)

    await db.flush()

    # If status changed to converted, emit event
    if old_status != lead.status and lead.status == "converted":
        await emit_event(Events.LEAD_CONVERTED, {
            "lead_id": str(lead.id),
            "tenant_id": str(tenant.id),
        })

    return LeadResponse.model_validate(lead)
