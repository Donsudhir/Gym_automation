"""
Phase 3 API Routes — Growth & Intelligence features.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ENDPOINTS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Body Transform:
  POST /growth/transform          — Generate body transformation image

Sales Intelligence:
  GET  /growth/sales/analytics    — Objection analytics
  POST /growth/sales/detect       — Detect objection in text (test utility)

Retention:
  POST /growth/retention/checkin/{member_id}  — Record a check-in
  GET  /growth/retention/inactive              — Get inactive members
  GET  /growth/retention/stats                 — Attendance statistics

Referrals:
  GET  /growth/referrals/{member_id}           — Referral stats for a member
  GET  /growth/referrals/{member_id}/code      — Get referral code
  GET  /growth/referrals/top                   — Top referrers leaderboard

Reputation:
  GET  /growth/reputation/eligible             — Members eligible for review
  POST /growth/reputation/request/{member_id}  — Send review request
  GET  /growth/reputation/stats                — Review collection stats
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.api.deps import get_current_tenant, get_current_user
from app.models.tenant import Tenant
from app.models.user import User

router = APIRouter(prefix="/growth", tags=["Phase 3 — Growth & Intelligence"])


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SCHEMAS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class TransformRequest(BaseModel):
    image_url: str = Field(..., description="URL of the body photo")
    goal: str = Field(default="general fitness", description="weight loss, muscle gain, general fitness")
    lead_id: Optional[uuid.UUID] = Field(None, description="Lead to associate with")
    member_id: Optional[uuid.UUID] = Field(None, description="Member to associate with")


class ObjectionDetectRequest(BaseModel):
    message: str = Field(..., description="Message text to analyze for objections")


class ReviewRequest(BaseModel):
    google_maps_link: str = Field(..., description="Google Maps review link for the gym")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# BODY TRANSFORMATION
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.post(
    "/transform",
    summary="Generate AI body transformation prediction",
    description="""
    Takes a body photo URL and generates a transformed version showing
    potential results after 6 months of training.
    
    ⚠️ Always includes disclaimer that results are AI predictions.
    
    **Requires Replicate API token** in tenant settings for real generation.
    Returns mock result if not configured (for development).
    """,
)
async def generate_body_transform(
    payload: TransformRequest,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.body_transform import BodyTransformService

    settings = tenant.settings or {}
    replicate_token = settings.get("replicate_api_token", "")

    service = BodyTransformService(db, replicate_token)
    return await service.generate_transformation(
        image_url=payload.image_url,
        goal=payload.goal,
        lead_id=payload.lead_id,
        member_id=payload.member_id,
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SALES INTELLIGENCE
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get(
    "/sales/analytics",
    summary="Get objection analytics for dashboard",
    description="Shows most common objections, counts, and conversion rates.",
)
async def get_sales_analytics(
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.sales_assistant import SalesAssistantService

    service = SalesAssistantService(db)
    return await service.get_objection_analytics(tenant.id)


@router.post(
    "/sales/detect",
    summary="Test objection detection on a message",
    description="Utility endpoint to test if a message contains a detectable objection.",
)
async def detect_objection(
    payload: ObjectionDetectRequest,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.sales_assistant import SalesAssistantService

    service = SalesAssistantService(db)
    result = service.detect_objection(payload.message)
    return result or {"type": None, "message": "No objection detected"}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# RETENTION & CHECK-INS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.post(
    "/retention/checkin/{member_id}",
    summary="Record a gym check-in for a member",
    description="Called when a member checks in via QR scan, manual entry, or WhatsApp.",
)
async def record_checkin(
    member_id: uuid.UUID,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.retention_referral import RetentionService

    service = RetentionService(db)
    return await service.record_checkin(member_id)


@router.get(
    "/retention/inactive",
    summary="Get inactive members (for re-engagement)",
    description="""
    Returns members categorized by absence duration:
    - mild (4+ days): friendly nudge
    - moderate (10+ days): special offer
    - severe (20+ days): personal call needed
    - expiring: membership ending within 7 days
    """,
)
async def get_inactive_members(
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.retention_referral import RetentionService

    service = RetentionService(db)
    return await service.get_inactive_members(tenant.id)


@router.get(
    "/retention/stats",
    summary="Attendance statistics for dashboard",
)
async def get_attendance_stats(
    days: int = Query(30, ge=7, le=365, description="Period in days"),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.retention_referral import RetentionService

    service = RetentionService(db)
    return await service.get_attendance_stats(tenant.id, days)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# REFERRALS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get(
    "/referrals/{member_id}",
    summary="Get referral stats for a member",
)
async def get_referral_stats(
    member_id: uuid.UUID,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.retention_referral import ReferralService

    service = ReferralService(db)
    return await service.get_referral_stats(member_id)


@router.get(
    "/referrals/{member_id}/code",
    summary="Get or create a referral code for a member",
)
async def get_referral_code(
    member_id: uuid.UUID,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.retention_referral import ReferralService

    service = ReferralService(db)
    code = await service.get_or_create_referral_code(member_id)
    return {
        "referral_code": code,
        "referral_link": f"/join/{tenant.slug}?ref={code}",
    }


@router.get(
    "/referrals/leaderboard/top",
    summary="Top referrers leaderboard",
)
async def get_top_referrers(
    limit: int = Query(10, ge=1, le=50),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.retention_referral import ReferralService

    service = ReferralService(db)
    return await service.get_top_referrers(tenant.id, limit)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# REPUTATION MANAGEMENT
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get(
    "/reputation/eligible",
    summary="Members eligible for review request",
)
async def get_review_eligible(
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.retention_referral import ReputationService

    service = ReputationService(db)
    members = await service.get_members_for_review_request(tenant.id)
    return {"eligible": members, "total": len(members)}


@router.post(
    "/reputation/request/{member_id}",
    summary="Send review request to a member",
)
async def send_review_request(
    member_id: uuid.UUID,
    payload: ReviewRequest,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.retention_referral import ReputationService

    service = ReputationService(db)
    return await service.send_review_request(member_id, payload.google_maps_link)


@router.get(
    "/reputation/stats",
    summary="Review collection statistics",
)
async def get_review_stats(
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.retention_referral import ReputationService

    service = ReputationService(db)
    return await service.get_review_stats(tenant.id)
