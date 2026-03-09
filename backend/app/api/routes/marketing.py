"""
Phase 5 API Routes — Ads & Marketing.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ENDPOINTS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Ad Tracking:
  GET  /marketing/ads/campaigns       — Campaign performance report
  GET  /marketing/ads/sources         — Lead source breakdown
  POST /marketing/ads/spend           — Record ad spend for a campaign

WhatsApp Broadcasts:
  GET  /marketing/whatsapp/templates  — Available broadcast templates
  GET  /marketing/whatsapp/segments   — Audience segments with counts
  POST /marketing/whatsapp/broadcast  — Send a broadcast message
  GET  /marketing/whatsapp/stats      — Broadcast delivery statistics
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.api.deps import get_current_tenant
from app.models.tenant import Tenant

router = APIRouter(prefix="/marketing", tags=["Phase 5 — Ads & Marketing"])


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SCHEMAS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class AdSpendRequest(BaseModel):
    campaign: str = Field(..., description="Campaign name (must match UTM campaign)")
    amount: float = Field(..., gt=0, description="Amount spent in ₹")


class BroadcastRequest(BaseModel):
    template_name: str = Field(..., description="Template name from available templates")
    segment: str = Field(..., description="Audience segment: all_members, new_members, all_leads, new_leads")
    variables: dict = Field(default_factory=dict, description="Template variable values")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "template_name": "new_offer",
                    "segment": "all_members",
                    "variables": {
                        "offer_details": "50% off first month for referrals",
                        "expiry": "March 31",
                    },
                }
            ]
        }
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# AD TRACKING ENDPOINTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get(
    "/ads/campaigns",
    summary="Get ad campaign performance report",
    description="""
    Shows performance for each UTM-tagged campaign:
    leads generated, conversions, conversion rate, cost per lead (if spend recorded).
    
    Data comes from UTM parameters on captured leads.
    """,
)
async def get_campaign_report(
    days: int = Query(30, ge=1, le=365, description="Period in days"),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.marketing import AdTrackingService

    service = AdTrackingService(db)
    return await service.get_campaign_report(tenant.id, days)


@router.get(
    "/ads/sources",
    summary="Lead source breakdown (pie chart data)",
    description="Shows what percentage of leads come from each source.",
)
async def get_source_breakdown(
    days: int = Query(30, ge=1, le=365),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.marketing import AdTrackingService

    service = AdTrackingService(db)
    return await service.get_source_breakdown(tenant.id, days)


@router.post(
    "/ads/spend",
    summary="Record ad spend for a campaign",
    description="""
    Record how much was spent on a campaign. This enables cost-per-lead
    calculation in the campaign report.
    
    Gym owners enter this manually, or it can be pulled from
    Google Ads API in a future integration.
    """,
)
async def record_ad_spend(
    payload: AdSpendRequest,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.marketing import AdTrackingService

    service = AdTrackingService(db)
    return await service.record_ad_spend(tenant.id, payload.campaign, payload.amount)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# WHATSAPP MARKETING BROADCAST ENDPOINTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get(
    "/whatsapp/templates",
    summary="Get available broadcast message templates",
    description="Returns all pre-approved WhatsApp templates for marketing broadcasts.",
)
async def get_broadcast_templates(
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.marketing import WhatsAppMarketingService

    service = WhatsAppMarketingService(db)
    return {"templates": service.get_available_templates()}


@router.get(
    "/whatsapp/segments",
    summary="Get audience segments with member counts",
    description="Shows available segments (all members, new, inactive, by plan) with counts.",
)
async def get_audience_segments(
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.marketing import WhatsAppMarketingService

    service = WhatsAppMarketingService(db)
    return await service.get_audience_segments(tenant.id)


@router.post(
    "/whatsapp/broadcast",
    summary="Send a WhatsApp broadcast to a segment",
    description="""
    Select a template, choose an audience, customize variables, and send.
    
    **Example:**
    Template: new_offer
    Segment: all_members
    Variables: {"offer_details": "50% off this week", "expiry": "Sunday"}
    
    Messages are queued and sent via WhatsApp Business API.
    Max 500 recipients per broadcast.
    """,
)
async def send_broadcast(
    payload: BroadcastRequest,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.marketing import WhatsAppMarketingService

    service = WhatsAppMarketingService(db)
    return await service.send_broadcast(
        tenant_id=tenant.id,
        template_name=payload.template_name,
        segment=payload.segment,
        variables=payload.variables,
    )


@router.get(
    "/whatsapp/stats",
    summary="Broadcast delivery statistics",
    description="Shows total messages sent, delivery rates, grouped by template.",
)
async def get_broadcast_stats(
    days: int = Query(30, ge=1, le=365),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.marketing import WhatsAppMarketingService

    service = WhatsAppMarketingService(db)
    return await service.get_broadcast_stats(tenant.id, days)
