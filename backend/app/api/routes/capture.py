"""
Lead Capture routes — QR codes, public forms, and UTM-tracked landing pages.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
LEAD CAPTURE CHANNELS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Leads enter our system from many sources. This module handles the
sources that DON'T go through the AI chatbot first:

  1. WALK-IN QR CODE: Gym prints a QR code on a standee.
     - Visitor scans → lands on /join/{gym_slug}
     - Fills a simple form (name, phone, goal)
     - Lead created in DB with source="walk_in"

  2. WEBSITE FORM: Standard contact/signup form on gym website.
     - POST /api/v1/capture/{gym_slug}/form
     - Lead created with source="website"

  3. LANDING PAGE: From Google Ads / Instagram Ads.
     - Same form endpoint but with UTM parameters
     - UTM params saved for ad attribution tracking

  4. REFERRAL LINK: Shared by existing members.
     - /join/{gym_slug}?ref={member_code}
     - Lead created with source="referral" + referrer_id

All these sources feed into the SAME lead pipeline:
  Lead created → event emitted → follow-up sequence starts → AI takes over on reply

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
QR CODE SYSTEM
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Each gym gets a unique QR code that links to:
  https://platform.com/join/{gym_slug}

This page (built in Phase 4 with Next.js) shows a mobile-optimized
quick form. For now, the API endpoint to process the form submission
is ready here.

The QR code is generated as an SVG that can be printed on standees,
flyers, or business cards.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import io
import uuid
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.events import Events, emit_event
from app.ai.extractors import normalize_phone, detect_goal
from app.models.lead import Lead
from app.models.member import Member
from app.models.tenant import Tenant

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/capture", tags=["Lead Capture"])


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SCHEMAS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class LeadCaptureForm(BaseModel):
    """
    Public lead capture form — no auth required.
    Used by QR code landing page, website form, and ad landing pages.

    Only name and phone are required — keep the friction LOW
    for maximum conversion. The AI chatbot will collect more details later.
    """
    name: str = Field(..., min_length=2, max_length=255, description="Full name")
    phone: str = Field(..., min_length=10, max_length=15, description="Phone number")
    email: Optional[str] = Field(None, description="Email (optional)")
    goal: Optional[str] = Field(None, description="Fitness goal (optional)")
    message: Optional[str] = Field(None, description="Any message or comment")

    # UTM tracking (auto-populated from URL params by the frontend)
    utm_source: Optional[str] = Field(None, description="UTM source (google, instagram, etc.)")
    utm_campaign: Optional[str] = Field(None, description="UTM campaign name")
    utm_medium: Optional[str] = Field(None, description="UTM medium (cpc, social, etc.)")

    # Referral (from ?ref=CODE in the URL)
    referral_code: Optional[str] = Field(None, description="Referral code from existing member")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "name": "Rahul Kumar",
                    "phone": "9876543210",
                    "goal": "weight loss",
                    "utm_source": "google",
                    "utm_campaign": "gym_ads_march",
                }
            ]
        }
    }


class LeadCaptureResponse(BaseModel):
    """Response after successful lead capture."""
    success: bool = True
    lead_id: str
    message: str = "Thanks for your interest! We'll reach out to you shortly."
    chat_url: Optional[str] = Field(None, description="URL to start AI chat")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# FORM SUBMISSION ENDPOINT
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.post(
    "/{tenant_slug}/form",
    response_model=LeadCaptureResponse,
    summary="Capture a lead from a form submission",
    description="""
    Public endpoint — no authentication required.
    
    **Used by:**
    - QR code landing page (walk-in scans at gym)
    - Website contact/signup form
    - Google Ads / Instagram Ads landing pages
    - Referral links shared by members
    
    **What happens after submission:**
    1. Lead is created in the database
    2. `lead.created` event is emitted
    3. Automated follow-up sequence begins (WhatsApp messages)
    4. Lead appears in the gym owner's CRM dashboard
    5. If phone configured, AI chatbot will reach out proactively
    
    **Duplicate handling:**
    If a lead with the same phone number already exists for this gym,
    we UPDATE the existing lead instead of creating a duplicate.
    """,
)
async def capture_lead_form(
    tenant_slug: str,
    payload: LeadCaptureForm,
    db: AsyncSession = Depends(get_db),
) -> LeadCaptureResponse:
    """Process a lead capture form submission."""

    # Look up tenant
    result = await db.execute(
        select(Tenant).where(Tenant.slug == tenant_slug, Tenant.is_active == True)
    )
    tenant = result.scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=404, detail="Gym not found")

    # Normalize phone number
    phone = normalize_phone(payload.phone)
    if not phone:
        raise HTTPException(status_code=400, detail="Invalid phone number")

    # Determine source based on available info
    source = "walk_in"  # Default for QR code
    if payload.utm_source:
        source = f"{payload.utm_source}_ads"  # e.g., "google_ads", "instagram_ads"
    elif payload.referral_code:
        source = "referral"

    # Detect goal from text if provided
    goal = None
    if payload.goal:
        goal = detect_goal(payload.goal) or payload.goal

    # Check for existing lead with same phone (avoid duplicates)
    existing = await db.execute(
        select(Lead).where(
            Lead.tenant_id == tenant.id,
            Lead.phone == phone,
        )
    )
    lead = existing.scalar_one_or_none()

    if lead:
        # Update existing lead with new info
        if payload.name:
            lead.name = payload.name
        if payload.email:
            lead.email = payload.email
        lead_data = lead.data or {}
        if goal:
            lead_data["goal"] = goal
        if payload.message:
            lead_data["message"] = payload.message
        lead.data = lead_data
        logger.info(f"Updated existing lead {lead.id} for {phone}")
    else:
        # Look up referrer if code provided
        referrer_id = None
        if payload.referral_code:
            ref_result = await db.execute(
                select(Member).where(
                    Member.tenant_id == tenant.id,
                    Member.referral_code == payload.referral_code,
                )
            )
            referrer = ref_result.scalar_one_or_none()
            if referrer:
                referrer_id = referrer.id

        # Create new lead
        lead = Lead(
            tenant_id=tenant.id,
            name=payload.name,
            phone=phone,
            email=payload.email,
            source=source,
            status="new",
            data={
                "name": payload.name,
                "phone": phone,
                **({"goal": goal} if goal else {}),
                **({"message": payload.message} if payload.message else {}),
            },
            utm_source=payload.utm_source,
            utm_campaign=payload.utm_campaign,
            utm_medium=payload.utm_medium,
            referrer_id=referrer_id,
        )
        db.add(lead)
        await db.flush()

        logger.info(f"New lead captured: {lead.id} via {source} for {tenant.slug}")

        # Emit event → triggers follow-up automation
        await emit_event(Events.LEAD_CREATED, {
            "lead_id": str(lead.id),
            "tenant_id": str(tenant.id),
            "source": source,
        })

    chat_url = f"/chat/{tenant_slug}?session={lead.id}"

    return LeadCaptureResponse(
        lead_id=str(lead.id),
        message=f"Thanks {payload.name}! 🎉 Someone from {tenant.name} will reach out to you soon.",
        chat_url=chat_url,
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# QR CODE GENERATION
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get(
    "/{tenant_slug}/qr",
    summary="Generate QR code for gym walk-in capture",
    description="""
    Returns an SVG QR code that links to the gym's lead capture form.
    
    **Usage:**
    - Print on a standee for gym entrance
    - Add to flyers, business cards, brochures
    - Display on TV screens in the gym
    
    The QR code links to: `https://yourplatform.com/join/{tenant_slug}`
    (This landing page is built in Phase 4 with Next.js)
    
    **Query params:**
    - `base_url`: Override the base URL (default: from settings)
    - `size`: QR code size in pixels (default: 400)
    """,
    response_class=Response,
)
async def generate_qr_code(
    tenant_slug: str,
    base_url: str = Query("https://gym.platform.com", description="Base URL for the QR link"),
    size: int = Query(400, ge=100, le=1000, description="QR code size in pixels"),
    db: AsyncSession = Depends(get_db),
):
    """Generate a QR code SVG for the gym's walk-in capture page."""

    # Verify tenant exists
    result = await db.execute(
        select(Tenant).where(Tenant.slug == tenant_slug, Tenant.is_active == True)
    )
    tenant = result.scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=404, detail="Gym not found")

    target_url = f"{base_url}/join/{tenant_slug}"

    # Generate QR code as SVG (using a simple library-free approach)
    # In production, use 'qrcode' or 'segno' library for proper QR codes
    svg = _generate_simple_qr_svg(target_url, size, tenant.name)

    return Response(
        content=svg,
        media_type="image/svg+xml",
        headers={"Content-Disposition": f"inline; filename=qr-{tenant_slug}.svg"},
    )


@router.get(
    "/{tenant_slug}/qr/info",
    summary="Get QR code info and download link",
    description="Returns the QR code URL and metadata for dashboard display.",
)
async def get_qr_info(
    tenant_slug: str,
    base_url: str = Query("https://gym.platform.com"),
    db: AsyncSession = Depends(get_db),
):
    """Return QR code metadata."""
    result = await db.execute(
        select(Tenant).where(Tenant.slug == tenant_slug, Tenant.is_active == True)
    )
    tenant = result.scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=404, detail="Gym not found")

    return {
        "tenant_slug": tenant_slug,
        "tenant_name": tenant.name,
        "target_url": f"{base_url}/join/{tenant_slug}",
        "qr_svg_url": f"/api/v1/capture/{tenant_slug}/qr?base_url={base_url}",
        "instructions": [
            "1. Download the QR code SVG from the URL above",
            "2. Print it on a standee or poster",
            "3. Place at your gym entrance",
            "4. Walk-in visitors scan → fill quick form → become leads!",
        ],
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# HELPER — Simple QR placeholder (replace with proper library in production)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _generate_simple_qr_svg(url: str, size: int, gym_name: str) -> str:
    """
    Generate a simple SVG with the QR URL encoded.

    ⚠️ NOTE: This is a PLACEHOLDER that generates a visual card with the URL.
    In production, install 'segno' library and generate actual QR codes:

        pip install segno
        import segno
        qr = segno.make(url)
        buffer = io.BytesIO()
        qr.save(buffer, kind='svg', scale=10)
        return buffer.getvalue().decode()

    For now, this returns a styled SVG card with the URL text.
    """
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size + 80}" viewBox="0 0 {size} {size + 80}">
  <rect width="{size}" height="{size + 80}" fill="white" rx="12"/>
  <rect x="10" y="10" width="{size - 20}" height="{size - 20}" fill="#f0f0f0" rx="8"/>
  <text x="{size // 2}" y="{size // 2 - 20}" text-anchor="middle" font-family="Arial" font-size="16" fill="#333">
    📱 Scan to Join
  </text>
  <text x="{size // 2}" y="{size // 2 + 10}" text-anchor="middle" font-family="monospace" font-size="11" fill="#666">
    {url}
  </text>
  <text x="{size // 2}" y="{size // 2 + 40}" text-anchor="middle" font-family="Arial" font-size="12" fill="#999">
    (Install 'segno' for real QR)
  </text>
  <rect x="10" y="{size}" width="{size - 20}" height="60" fill="#1a1a2e" rx="0 0 8 8"/>
  <text x="{size // 2}" y="{size + 35}" text-anchor="middle" font-family="Arial" font-weight="bold" font-size="18" fill="white">
    {gym_name}
  </text>
</svg>"""
