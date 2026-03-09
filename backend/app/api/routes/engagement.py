"""
Phase 2 API Routes — follow-ups, plans, progress, motivation.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ENDPOINTS OVERVIEW
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Follow-Ups:
  POST /engagement/follow-ups/enroll/{lead_id}     — Enroll lead in sequence
  GET  /engagement/follow-ups/tasks/{lead_id}      — Get lead's follow-up tasks
  POST /engagement/follow-ups/process              — Manually trigger processing
  GET  /engagement/follow-ups/stats                — Follow-up statistics

Plans:
  POST /engagement/plans/{lead_id}/diet            — Generate diet plan
  POST /engagement/plans/{lead_id}/workout         — Generate workout plan
  POST /engagement/plans/{lead_id}/starter-pack    — Generate both plans

Bookings (enhanced):
  GET  /engagement/bookings/slots/{date}           — Available slots for a date
  GET  /engagement/bookings/upcoming               — Upcoming bookings

Progress:
  POST /engagement/progress/{member_id}            — Log progress
  GET  /engagement/progress/{member_id}/history    — Progress history
  GET  /engagement/progress/{member_id}/summary    — Progress summary

Motivation:
  GET  /engagement/motivation/preview              — Preview a motivation message
  POST /engagement/motivation/send                 — Send to all members now
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import uuid
from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.api.deps import get_current_tenant, get_current_user
from app.models.tenant import Tenant
from app.models.user import User

router = APIRouter(prefix="/engagement", tags=["Phase 2 — Engagement"])


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SCHEMAS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class PlanRequest(BaseModel):
    days: int = Field(default=7, ge=1, le=30, description="Number of days")
    diet_preference: str = Field(default="no restrictions", description="Dietary preference")


class ProgressLogRequest(BaseModel):
    weight_kg: Optional[float] = Field(None, ge=20, le=300, description="Weight in kg")
    body_fat_percent: Optional[float] = Field(None, ge=1, le=60, description="Body fat %")
    photo_url: Optional[str] = Field(None, description="Progress photo URL")
    notes: Optional[str] = Field(None, max_length=500, description="Notes")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# FOLLOW-UP ENDPOINTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.post(
    "/follow-ups/enroll/{lead_id}",
    summary="Enroll a lead in follow-up sequence",
    description="""
    Manually enroll a lead in the default follow-up sequence.
    This also happens automatically when a lead is created, but 
    this endpoint lets you re-enroll or enroll manually.
    """,
)
async def enroll_in_followup(
    lead_id: uuid.UUID,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.automation.follow_ups import FollowUpService

    service = FollowUpService(db)
    tasks = await service.enroll_lead(lead_id, tenant.id)

    return {
        "success": True,
        "lead_id": str(lead_id),
        "tasks_created": len(tasks),
        "schedule": [
            {
                "step": i,
                "scheduled_at": t.scheduled_at.isoformat(),
                "status": t.status,
            }
            for i, t in enumerate(tasks)
        ],
    }


@router.get(
    "/follow-ups/tasks/{lead_id}",
    summary="Get follow-up tasks for a lead",
)
async def get_follow_up_tasks(
    lead_id: uuid.UUID,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.automation.follow_ups import FollowUpService

    service = FollowUpService(db)
    tasks = await service.get_lead_tasks(lead_id)

    return {
        "lead_id": str(lead_id),
        "tasks": [
            {
                "id": str(t.id),
                "step_index": t.step_index,
                "scheduled_at": t.scheduled_at.isoformat(),
                "sent_at": t.sent_at.isoformat() if t.sent_at else None,
                "status": t.status,
            }
            for t in tasks
        ],
    }


@router.post(
    "/follow-ups/process",
    summary="Manually trigger follow-up processing",
    description="Process all due follow-up tasks NOW (instead of waiting for Celery Beat).",
)
async def process_follow_ups(
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.automation.follow_ups import FollowUpService

    service = FollowUpService(db)
    results = await service.process_due_tasks()

    return {
        "processed": len(results),
        "results": results,
    }


@router.get(
    "/follow-ups/stats",
    summary="Follow-up statistics for dashboard",
)
async def get_follow_up_stats(
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.automation.follow_ups import FollowUpService

    service = FollowUpService(db)
    return await service.get_pending_stats(tenant.id)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PLAN GENERATION ENDPOINTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.post(
    "/plans/{lead_id}/diet",
    summary="Generate a personalized diet plan",
    description="""
    Uses AI to generate a custom diet plan based on the lead's data
    (age, weight, goal). The plan uses Indian food items and is
    formatted for WhatsApp readability.
    """,
)
async def generate_diet_plan(
    lead_id: uuid.UUID,
    payload: PlanRequest = PlanRequest(),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.plan_generator import PlanGenerator

    generator = PlanGenerator(db)
    result = await generator.generate_diet_plan(
        lead_id=lead_id,
        tenant_id=tenant.id,
        days=payload.days,
        diet_preference=payload.diet_preference,
    )

    if not result["success"]:
        raise HTTPException(status_code=400, detail=result.get("error", "Failed to generate plan"))

    return result


@router.post(
    "/plans/{lead_id}/workout",
    summary="Generate a personalized workout plan",
)
async def generate_workout_plan(
    lead_id: uuid.UUID,
    payload: PlanRequest = PlanRequest(),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.plan_generator import PlanGenerator

    generator = PlanGenerator(db)
    result = await generator.generate_workout_plan(
        lead_id=lead_id,
        tenant_id=tenant.id,
        days=payload.days,
    )

    if not result["success"]:
        raise HTTPException(status_code=400, detail=result.get("error", "Failed to generate plan"))

    return result


@router.post(
    "/plans/{lead_id}/starter-pack",
    summary="Generate diet + workout starter pack",
    description="""
    Generates BOTH a diet and workout plan as a "starter pack".
    This is the WOW moment — sent after collecting lead info.
    Creates a strong emotional hook that drives trial bookings.
    """,
)
async def generate_starter_pack(
    lead_id: uuid.UUID,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.plan_generator import PlanGenerator

    generator = PlanGenerator(db)
    return await generator.generate_starter_pack(lead_id, tenant.id)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# BOOKING ENHANCEMENT ENDPOINTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get(
    "/bookings/slots/{target_date}",
    summary="Get available booking slots for a date",
    description="Returns all available trainer time slots for a given date.",
)
async def get_available_slots(
    target_date: date,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.booking_service import BookingService

    service = BookingService(db)
    slots = await service.get_available_slots(tenant.id, target_date)

    return {
        "date": target_date.isoformat(),
        "available_slots": slots,
        "total_slots": len(slots),
    }


@router.get(
    "/bookings/upcoming",
    summary="Get upcoming bookings (next 7 days)",
)
async def get_upcoming_bookings(
    days: int = Query(7, ge=1, le=30),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.booking_service import BookingService

    service = BookingService(db)
    bookings = await service.get_upcoming_bookings(tenant.id, days)

    return {
        "upcoming": [
            {
                "id": str(b.id),
                "type": b.booking_type,
                "scheduled_at": b.scheduled_at.isoformat(),
                "status": b.status,
                "notes": b.notes,
            }
            for b in bookings
        ],
        "total": len(bookings),
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PROGRESS TRACKING ENDPOINTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.post(
    "/progress/{member_id}",
    summary="Log progress for a member",
    description="Record weight, body fat, or progress photo.",
)
async def log_progress(
    member_id: uuid.UUID,
    payload: ProgressLogRequest,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.progress_motivation import ProgressService

    service = ProgressService(db)
    return await service.log_progress(
        member_id=member_id,
        weight_kg=payload.weight_kg,
        body_fat_percent=payload.body_fat_percent,
        photo_url=payload.photo_url,
        notes=payload.notes,
    )


@router.get(
    "/progress/{member_id}/history",
    summary="Get progress history for charts",
)
async def get_progress_history(
    member_id: uuid.UUID,
    limit: int = Query(30, ge=1, le=365),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.progress_motivation import ProgressService

    service = ProgressService(db)
    return await service.get_progress_history(member_id, limit)


@router.get(
    "/progress/{member_id}/summary",
    summary="Get progress summary",
)
async def get_progress_summary(
    member_id: uuid.UUID,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.progress_motivation import ProgressService

    service = ProgressService(db)
    return await service.get_progress_summary(member_id)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# MOTIVATION MESSAGE ENDPOINTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get(
    "/motivation/preview",
    summary="Preview a motivation message",
    description="Returns a sample motivation message. Use to test before sending.",
)
async def preview_motivation(
    name: str = Query("Champion", description="Member name to personalize"),
    use_ai: bool = Query(False, description="Generate with AI (uses tokens)"),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.progress_motivation import MotivationService

    service = MotivationService(db)
    message = await service.get_daily_message(name, use_ai=use_ai)
    return {"message": message, "name": name, "ai_generated": use_ai}


@router.post(
    "/motivation/send",
    summary="Send motivation to all active members NOW",
    description="Manually trigger daily motivation send (instead of waiting for scheduled time).",
)
async def send_motivation_now(
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.progress_motivation import MotivationService

    service = MotivationService(db)
    results = await service.send_daily_motivation(tenant.id)

    return {
        "sent_to": len(results),
        "results": results[:10],  # Return first 10 for preview
    }


@router.get(
    "/motivation/pool",
    summary="Get all motivation messages",
    description="Returns the full pool of built-in + custom motivation messages.",
)
async def get_message_pool(
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    from app.services.progress_motivation import MotivationService

    service = MotivationService(db)
    pool = await service.get_message_pool(tenant.id)
    return {"messages": pool, "total": len(pool)}
