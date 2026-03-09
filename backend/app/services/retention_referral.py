"""
Member Retention & Referral Automation + Reputation Management.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
RETENTION SYSTEM
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Track member attendance (check-ins) and trigger re-engagement when
members go inactive:

  4 days absent   → Friendly check-in message
  10 days absent  → Special offer + trainer follow-up
  20 days absent  → Alert gym owner for personal call
  Membership expiring in 7 days → Renewal reminder

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
REFERRAL SYSTEM
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Every member gets a unique referral link:
  /join/{gym_slug}?ref={MEMBER_CODE}

When a new lead signs up via referral → referrer gets a reward message.
When the referred lead CONVERTS → referrer gets a bonus notification.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
REPUTATION MANAGEMENT
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Automate Google Reviews collection:
  - After 2 weeks of membership → send review request
  - If member responds positively → send Google Maps review link
  - If member responds negatively → alert gym owner (don't send link!)
  - Track: requests sent vs. reviews received
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import uuid
import string
import random
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.member import Member
from app.models.lead import Lead
from app.models.tenant import Tenant
from app.core.events import Events, emit_event

logger = logging.getLogger(__name__)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# CHECK-IN MODEL (stored in member.data as JSONB)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# Check-ins stored as:
# member.data = {
#   "checkins": ["2026-03-01", "2026-03-03", "2026-03-05", ...],
#   "last_checkin": "2026-03-05",
#   "referral_code": "FIT7X3K",
#   "referrals": [{"lead_id": "...", "date": "...", "converted": false}],
# }


class RetentionService:
    """
    Track member attendance and trigger re-engagement for inactive members.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def record_checkin(self, member_id: uuid.UUID) -> dict:
        """
        Record a gym check-in for a member.

        Can be triggered by:
          - QR code scan at gym entrance
          - Manual entry by trainer/staff in dashboard
          - Member self-report via WhatsApp ("I'm at the gym")
        """
        result = await self.db.execute(select(Member).where(Member.id == member_id))
        member = result.scalar_one_or_none()
        if not member:
            return {"success": False, "error": "Member not found"}

        today = date.today().isoformat()
        data = member.data or {}

        checkins = data.get("checkins", [])
        if today not in checkins:
            checkins.append(today)
        data["checkins"] = checkins
        data["last_checkin"] = today
        member.data = data
        await self.db.flush()

        await emit_event(Events.CHECKIN_RECORDED, {
            "member_id": str(member_id),
            "tenant_id": str(member.tenant_id),
            "date": today,
        })

        return {
            "success": True,
            "member": member.name,
            "date": today,
            "total_checkins": len(checkins),
            "message": f"Great job {member.name}! That's check-in #{len(checkins)}! 💪",
        }

    async def get_inactive_members(self, tenant_id: uuid.UUID) -> dict:
        """
        Find members who haven't checked in recently.

        Returns categorized lists:
          - mild (4+ days absent) → friendly nudge
          - moderate (10+ days absent) → offer + trainer follow-up
          - severe (20+ days absent) → personal call needed
          - expiring (membership ends within 7 days) → renewal reminder
        """
        result = await self.db.execute(
            select(Member).where(
                Member.tenant_id == tenant_id,
                Member.status == "active",
            )
        )
        members = result.scalars().all()
        today = date.today()

        mild = []      # 4+ days
        moderate = []  # 10+ days
        severe = []    # 20+ days
        expiring = []  # membership ending soon

        for member in members:
            data = member.data or {}
            last_checkin_str = data.get("last_checkin")

            # Check attendance
            if last_checkin_str:
                last_checkin = date.fromisoformat(last_checkin_str)
                days_absent = (today - last_checkin).days
            else:
                days_absent = 999  # Never checked in

            member_info = {
                "id": str(member.id),
                "name": member.name,
                "phone": member.phone,
                "days_absent": days_absent,
                "last_checkin": last_checkin_str,
                "plan": member.plan,
            }

            if days_absent >= 20:
                severe.append(member_info)
            elif days_absent >= 10:
                moderate.append(member_info)
            elif days_absent >= 4:
                mild.append(member_info)

            # Check membership expiry
            if member.end_date:
                days_until_expiry = (member.end_date - today).days
                if 0 < days_until_expiry <= 7:
                    expiring.append({
                        **member_info,
                        "days_until_expiry": days_until_expiry,
                        "end_date": member.end_date.isoformat(),
                    })

        return {
            "mild_absent": mild,
            "moderate_absent": moderate,
            "severe_absent": severe,
            "expiring_soon": expiring,
            "summary": {
                "total_active": len(members),
                "mild_count": len(mild),
                "moderate_count": len(moderate),
                "severe_count": len(severe),
                "expiring_count": len(expiring),
            },
        }

    async def get_attendance_stats(
        self, tenant_id: uuid.UUID, days: int = 30
    ) -> dict:
        """Get attendance statistics for the dashboard."""
        result = await self.db.execute(
            select(Member).where(
                Member.tenant_id == tenant_id,
                Member.status == "active",
            )
        )
        members = result.scalars().all()

        cutoff = date.today() - timedelta(days=days)
        total_checkins = 0
        active_members = 0  # Checked in at least once in the period

        for member in members:
            data = member.data or {}
            checkins = data.get("checkins", [])
            recent = [c for c in checkins if c >= cutoff.isoformat()]
            total_checkins += len(recent)
            if recent:
                active_members += 1

        return {
            "period_days": days,
            "total_members": len(members),
            "active_members": active_members,
            "inactive_members": len(members) - active_members,
            "total_checkins": total_checkins,
            "avg_checkins_per_member": round(total_checkins / len(members), 1) if members else 0,
            "attendance_rate": round(active_members / len(members) * 100, 1) if members else 0,
        }


class ReferralService:
    """
    Manages member referral program.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    def generate_referral_code(self) -> str:
        """Generate a unique 8-character referral code."""
        chars = string.ascii_uppercase + string.digits
        return "".join(random.choices(chars, k=8))

    async def get_or_create_referral_code(self, member_id: uuid.UUID) -> str:
        """Get a member's referral code, creating one if it doesn't exist."""
        result = await self.db.execute(select(Member).where(Member.id == member_id))
        member = result.scalar_one_or_none()
        if not member:
            return ""

        if member.referral_code:
            return member.referral_code

        # Generate and save a unique code
        for _ in range(10):  # Try 10 times to get a unique code
            code = self.generate_referral_code()
            existing = await self.db.execute(
                select(Member).where(Member.referral_code == code)
            )
            if not existing.scalar_one_or_none():
                member.referral_code = code
                await self.db.flush()
                return code

        return ""

    async def get_referral_stats(self, member_id: uuid.UUID) -> dict:
        """Get referral stats for a specific member."""
        result = await self.db.execute(select(Member).where(Member.id == member_id))
        member = result.scalar_one_or_none()
        if not member:
            return {"error": "Member not found"}

        # Count leads referred by this member
        referred_leads = await self.db.execute(
            select(func.count(Lead.id)).where(Lead.referrer_id == member_id)
        )
        total_referred = referred_leads.scalar() or 0

        # Count converted referrals
        converted = await self.db.execute(
            select(func.count(Lead.id)).where(
                Lead.referrer_id == member_id,
                Lead.status == "converted",
            )
        )
        total_converted = converted.scalar() or 0

        code = await self.get_or_create_referral_code(member_id)

        return {
            "member_name": member.name,
            "referral_code": code,
            "referral_link": f"/join/{member.tenant_id}?ref={code}",
            "total_referred": total_referred,
            "total_converted": total_converted,
            "conversion_rate": round(total_converted / total_referred * 100, 1) if total_referred > 0 else 0,
        }

    async def get_top_referrers(self, tenant_id: uuid.UUID, limit: int = 10) -> list[dict]:
        """Get top referrers for the leaderboard / dashboard."""
        result = await self.db.execute(
            select(
                Lead.referrer_id,
                func.count(Lead.id).label("referral_count"),
            )
            .where(
                Lead.tenant_id == tenant_id,
                Lead.referrer_id.isnot(None),
            )
            .group_by(Lead.referrer_id)
            .order_by(func.count(Lead.id).desc())
            .limit(limit)
        )
        rows = result.all()

        top = []
        for referrer_id, count in rows:
            member_result = await self.db.execute(
                select(Member).where(Member.id == referrer_id)
            )
            member = member_result.scalar_one_or_none()
            if member:
                top.append({
                    "member_id": str(member.id),
                    "name": member.name,
                    "referral_count": count,
                    "referral_code": member.referral_code,
                })

        return top


class ReputationService:
    """
    Automates Google Review collection for gyms.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_members_for_review_request(self, tenant_id: uuid.UUID) -> list[dict]:
        """
        Find members who:
          - Have been a member for 14+ days
          - Haven't been asked for a review yet
          - Are active

        Returns list of members eligible for review request.
        """
        result = await self.db.execute(
            select(Member).where(
                Member.tenant_id == tenant_id,
                Member.status == "active",
                Member.start_date <= date.today() - timedelta(days=14),
            )
        )
        members = result.scalars().all()

        eligible = []
        for member in members:
            data = member.data or {}
            if not data.get("review_requested"):
                eligible.append({
                    "id": str(member.id),
                    "name": member.name,
                    "phone": member.phone,
                    "member_since": member.start_date.isoformat(),
                    "days_as_member": (date.today() - member.start_date).days,
                })

        return eligible

    async def send_review_request(
        self,
        member_id: uuid.UUID,
        google_maps_link: str,
    ) -> dict:
        """
        Send a review request to a member.

        The message asks for feedback first:
          "How's your experience so far?"
          - Positive → send Google Maps link
          - Negative → alert gym owner, DON'T send link

        For now, we mark the member as requested and return the message.
        Actual sending happens via WhatsApp channel.
        """
        result = await self.db.execute(select(Member).where(Member.id == member_id))
        member = result.scalar_one_or_none()
        if not member:
            return {"success": False, "error": "Member not found"}

        message = (
            f"Hey {member.name}! 😊 It's been a great {(date.today() - member.start_date).days} days "
            f"since you joined. We'd love to know — how's your experience been so far?\n\n"
            f"Reply 'great' or 'good' and we'll send you a quick link to share your feedback! 🙏"
        )

        # Mark as requested
        data = member.data or {}
        data["review_requested"] = True
        data["review_requested_date"] = date.today().isoformat()
        data["google_maps_link"] = google_maps_link
        member.data = data
        await self.db.flush()

        logger.info(f"Review request prepared for member {member.name}")

        return {
            "success": True,
            "member": member.name,
            "message": message,
            "google_maps_link": google_maps_link,
            "note": "Send this message via WhatsApp. If they respond positively, send the Google Maps link.",
        }

    async def get_review_stats(self, tenant_id: uuid.UUID) -> dict:
        """Get review collection stats for the dashboard."""
        result = await self.db.execute(
            select(Member).where(
                Member.tenant_id == tenant_id,
                Member.status == "active",
            )
        )
        members = result.scalars().all()

        requested = 0
        reviewed = 0

        for member in members:
            data = member.data or {}
            if data.get("review_requested"):
                requested += 1
            if data.get("review_submitted"):
                reviewed += 1

        return {
            "total_active_members": len(members),
            "review_requested": requested,
            "review_submitted": reviewed,
            "response_rate": round(reviewed / requested * 100, 1) if requested > 0 else 0,
            "eligible_for_request": len(members) - requested,
        }
