"""
Dashboard stats route — overview numbers for the CRM dashboard.
"""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.api.deps import get_current_tenant
from app.models.booking import Booking
from app.models.lead import Lead
from app.models.member import Member
from app.models.tenant import Tenant

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/stats")
async def get_dashboard_stats(
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """
    Overview numbers for the gym owner's dashboard.
    Returns: total leads, today's leads, active members,
    upcoming bookings, conversion rate.
    """
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_ago = now - timedelta(days=7)
    month_ago = now - timedelta(days=30)

    # Total leads
    total_leads = await db.execute(
        select(func.count(Lead.id)).where(Lead.tenant_id == tenant.id)
    )

    # Today's leads
    today_leads = await db.execute(
        select(func.count(Lead.id)).where(
            Lead.tenant_id == tenant.id,
            Lead.created_at >= today_start,
        )
    )

    # This week's leads
    week_leads = await db.execute(
        select(func.count(Lead.id)).where(
            Lead.tenant_id == tenant.id,
            Lead.created_at >= week_ago,
        )
    )

    # Active members
    active_members = await db.execute(
        select(func.count(Member.id)).where(
            Member.tenant_id == tenant.id,
            Member.status == "active",
        )
    )

    # Upcoming bookings (pending or confirmed)
    upcoming_bookings = await db.execute(
        select(func.count(Booking.id)).where(
            Booking.tenant_id == tenant.id,
            Booking.scheduled_at >= now,
            Booking.status.in_(["pending", "confirmed"]),
        )
    )

    # Converted leads (this month)
    converted = await db.execute(
        select(func.count(Lead.id)).where(
            Lead.tenant_id == tenant.id,
            Lead.status == "converted",
            Lead.created_at >= month_ago,
        )
    )

    # Leads by source (pie chart data)
    source_stats = await db.execute(
        select(Lead.source, func.count(Lead.id))
        .where(Lead.tenant_id == tenant.id)
        .group_by(Lead.source)
    )

    total = total_leads.scalar() or 0
    converted_count = converted.scalar() or 0

    return {
        "total_leads": total,
        "today_leads": today_leads.scalar() or 0,
        "week_leads": week_leads.scalar() or 0,
        "active_members": active_members.scalar() or 0,
        "upcoming_bookings": upcoming_bookings.scalar() or 0,
        "converted_this_month": converted_count,
        "conversion_rate": round((converted_count / total * 100), 1) if total > 0 else 0,
        "leads_by_source": {
            row[0]: row[1] for row in source_stats.all()
        },
    }
