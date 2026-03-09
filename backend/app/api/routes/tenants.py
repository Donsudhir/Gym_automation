"""
Tenant (Gym) management routes.

💡 LEARNING: Only super_admins can create/list all tenants.
   Gym owners can only view/update their own tenant.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.api.deps import get_current_user, get_current_tenant, require_role
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.tenant import TenantCreate, TenantResponse, TenantUpdate

router = APIRouter(prefix="/tenants", tags=["Tenants (Gyms)"])


@router.post("/", response_model=TenantResponse, status_code=201)
async def create_tenant(
    payload: TenantCreate,
    current_user: User = Depends(require_role("super_admin")),
    db: AsyncSession = Depends(get_db),
):
    """Create a new gym tenant. Super admin only."""
    # Check slug uniqueness
    existing = await db.execute(
        select(Tenant).where(Tenant.slug == payload.slug)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Slug '{payload.slug}' already taken",
        )

    tenant = Tenant(**payload.model_dump())
    db.add(tenant)
    await db.flush()

    return TenantResponse.model_validate(tenant)


@router.get("/", response_model=list[TenantResponse])
async def list_tenants(
    current_user: User = Depends(require_role("super_admin")),
    db: AsyncSession = Depends(get_db),
):
    """List all gym tenants. Super admin only."""
    result = await db.execute(select(Tenant).order_by(Tenant.created_at.desc()))
    tenants = result.scalars().all()
    return [TenantResponse.model_validate(t) for t in tenants]


@router.get("/me", response_model=TenantResponse)
async def get_my_tenant(
    tenant: Tenant = Depends(get_current_tenant),
):
    """Get the current user's gym details."""
    return TenantResponse.model_validate(tenant)


@router.put("/me", response_model=TenantResponse)
async def update_my_tenant(
    payload: TenantUpdate,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Update the current user's gym settings."""
    update_data = payload.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(tenant, field, value)

    await db.flush()
    return TenantResponse.model_validate(tenant)
