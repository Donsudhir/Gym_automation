"""
Ads & Marketing Services — Google Ads tracking, Instagram lead gen,
WhatsApp marketing broadcasts.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PHASE 5 OVERVIEW
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

This phase is MORE service than code. Most of the ad management is done
in Google Ads / Meta Ads dashboards. Our platform's role is:

  5A. Google Ads: TRACKING infrastructure
      - UTM parameter capture (already done in leads/capture)
      - Conversion tracking pixel data
      - Pull ad spend/clicks/leads into our dashboard via Google Ads API
      - Show cost-per-lead and ROI to gym owners

  5B. Instagram Lead Gen: ManyChat integration
      - Already built in Phase 1C (instagram.py + ManyChat webhook)
      - This adds: campaign performance tracking
      - Lead source attribution (which post/ad generated the lead)

  5C. WhatsApp Marketing: Broadcast system
      - Send pre-approved template messages to member segments
      - Schedule broadcasts (Celery)
      - Track delivery stats
      - Audience segmentation (all, new, inactive, by plan)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import uuid
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.lead import Lead
from app.models.member import Member
from app.models.message_log import MessageLog
from app.models.tenant import Tenant

logger = logging.getLogger(__name__)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 5A. AD PERFORMANCE TRACKING
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class AdTrackingService:
    """
    Tracks ad performance by analyzing UTM-tagged leads.

    Every lead captured via ads has UTM parameters:
      utm_source: "google" | "instagram" | "facebook"
      utm_campaign: "march_weight_loss" | "summer_offer"
      utm_medium: "cpc" | "social" | "display"

    We aggregate these to show gym owners:
      - How many leads each campaign generated
      - Cost per lead (if ad spend is entered)
      - Which campaigns convert best
      - ROI per campaign

    Usage:
        service = AdTrackingService(db)
        report = await service.get_campaign_report(tenant_id)
        sources = await service.get_source_breakdown(tenant_id)
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_campaign_report(
        self,
        tenant_id: uuid.UUID,
        days: int = 30,
    ) -> dict:
        """
        Get performance report grouped by UTM campaign.

        Returns:
        {
            "campaigns": [
                {
                    "campaign": "march_weight_loss",
                    "source": "google",
                    "leads": 45,
                    "converted": 12,
                    "conversion_rate": 26.7,
                    "cost_per_lead": 150.0,  # if spend data available
                },
                ...
            ],
            "totals": { "leads": 120, "converted": 35, "spend": 18000 }
        }
        """
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)

        # Get leads with UTM data
        result = await self.db.execute(
            select(
                Lead.utm_campaign,
                Lead.utm_source,
                Lead.utm_medium,
                func.count(Lead.id).label("total_leads"),
                func.count(
                    Lead.id
                ).filter(Lead.status == "converted").label("converted"),
            )
            .where(
                Lead.tenant_id == tenant_id,
                Lead.utm_campaign.isnot(None),
                Lead.created_at >= cutoff,
            )
            .group_by(Lead.utm_campaign, Lead.utm_source, Lead.utm_medium)
            .order_by(func.count(Lead.id).desc())
        )
        rows = result.all()

        # Load tenant for spend data
        tenant_result = await self.db.execute(
            select(Tenant).where(Tenant.id == tenant_id)
        )
        tenant = tenant_result.scalar_one_or_none()
        spend_data = (tenant.settings or {}).get("ad_spend", {}) if tenant else {}

        campaigns = []
        total_leads = 0
        total_converted = 0

        for row in rows:
            campaign_name = row[0] or "unknown"
            leads_count = row[3]
            converted_count = row[4]
            campaign_spend = spend_data.get(campaign_name, 0)

            campaigns.append({
                "campaign": campaign_name,
                "source": row[1] or "unknown",
                "medium": row[2] or "unknown",
                "leads": leads_count,
                "converted": converted_count,
                "conversion_rate": round(converted_count / leads_count * 100, 1) if leads_count > 0 else 0,
                "spend": campaign_spend,
                "cost_per_lead": round(campaign_spend / leads_count, 1) if leads_count > 0 and campaign_spend > 0 else None,
            })

            total_leads += leads_count
            total_converted += converted_count

        total_spend = sum(c["spend"] for c in campaigns)

        return {
            "period_days": days,
            "campaigns": campaigns,
            "totals": {
                "leads": total_leads,
                "converted": total_converted,
                "spend": total_spend,
                "overall_conversion_rate": round(total_converted / total_leads * 100, 1) if total_leads > 0 else 0,
                "avg_cost_per_lead": round(total_spend / total_leads, 1) if total_leads > 0 and total_spend > 0 else None,
            },
        }

    async def get_source_breakdown(
        self,
        tenant_id: uuid.UUID,
        days: int = 30,
    ) -> dict:
        """
        Break down leads by source (Google, Instagram, WhatsApp, Walk-in, etc.)
        Used for the pie chart on the dashboard.
        """
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)

        result = await self.db.execute(
            select(
                Lead.source,
                func.count(Lead.id).label("count"),
            )
            .where(
                Lead.tenant_id == tenant_id,
                Lead.created_at >= cutoff,
            )
            .group_by(Lead.source)
            .order_by(func.count(Lead.id).desc())
        )
        rows = result.all()

        sources = {row[0]: row[1] for row in rows}
        total = sum(sources.values())

        return {
            "period_days": days,
            "sources": sources,
            "total": total,
            "percentages": {
                s: round(c / total * 100, 1) if total > 0 else 0
                for s, c in sources.items()
            },
        }

    async def record_ad_spend(
        self,
        tenant_id: uuid.UUID,
        campaign: str,
        amount: float,
    ) -> dict:
        """
        Record ad spend for a campaign. Gym owner enters this manually
        (or we pull from Google Ads API if configured).
        """
        result = await self.db.execute(
            select(Tenant).where(Tenant.id == tenant_id)
        )
        tenant = result.scalar_one_or_none()
        if not tenant:
            return {"success": False, "error": "Tenant not found"}

        settings = tenant.settings or {}
        spend = settings.get("ad_spend", {})
        spend[campaign] = spend.get(campaign, 0) + amount
        settings["ad_spend"] = spend
        tenant.settings = settings
        await self.db.flush()

        return {"success": True, "campaign": campaign, "total_spend": spend[campaign]}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 5C. WHATSAPP MARKETING BROADCAST SYSTEM
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# Pre-approved template messages for marketing broadcasts
DEFAULT_BROADCAST_TEMPLATES = {
    "new_offer": {
        "name": "new_offer",
        "message": "🎉 Hey {name}! {gym_name} has a special offer for you — {offer_details}. Valid till {expiry}. Reply YES to claim!",
        "description": "Announce a new offer or discount",
    },
    "transformation_story": {
        "name": "transformation_story",
        "message": "💪 {name}, check out this amazing transformation at {gym_name}! {member_name} achieved {result} in just {duration}. You can too! 🔥",
        "description": "Share a member transformation story",
    },
    "challenge_invite": {
        "name": "challenge_invite",
        "message": "🏆 Hey {name}! We're starting a {challenge_name} at {gym_name}. It's {duration} long and FREE for members. Want in? Reply JOIN!",
        "description": "Invite to a fitness challenge",
    },
    "seasonal_discount": {
        "name": "seasonal_discount",
        "message": "☀️ {name}, {season} special at {gym_name}! Get {discount}% off on {plan_name}. Limited time — DM us or reply GET to know more!",
        "description": "Seasonal or festive discount",
    },
    "renewal_reminder": {
        "name": "renewal_reminder",
        "message": "Hey {name}! Your {plan_name} at {gym_name} is expiring in {days_left} days. Renew now and get {bonus}! Reply RENEW or visit us.",
        "description": "Membership renewal reminder",
    },
}


class WhatsAppMarketingService:
    """
    Manages WhatsApp broadcast campaigns.

    Gym owners can:
      1. Select a template
      2. Choose an audience segment
      3. Customize the message variables
      4. Schedule or send immediately
      5. Track delivery stats

    Usage:
        service = WhatsAppMarketingService(db)
        result = await service.send_broadcast(
            tenant_id=tenant.id,
            template="new_offer",
            segment="all_members",
            variables={"offer_details": "50% off first month"},
        )
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_audience_segments(self, tenant_id: uuid.UUID) -> dict:
        """
        Get available audience segments with counts.

        Segments:
          - all_members: everyone with active membership
          - new_members: joined in last 30 days
          - inactive: no check-in in 7+ days
          - by_plan: grouped by membership plan
          - all_leads: all leads (for re-engagement)
          - new_leads: leads from last 7 days
        """
        today = date.today()
        thirty_days_ago = today - timedelta(days=30)
        seven_days_ago = today - timedelta(days=7)

        # Members
        all_members = await self.db.execute(
            select(func.count(Member.id)).where(
                Member.tenant_id == tenant_id, Member.status == "active"
            )
        )
        new_members = await self.db.execute(
            select(func.count(Member.id)).where(
                Member.tenant_id == tenant_id,
                Member.status == "active",
                Member.start_date >= thirty_days_ago,
            )
        )

        # Leads
        all_leads = await self.db.execute(
            select(func.count(Lead.id)).where(Lead.tenant_id == tenant_id)
        )
        new_leads = await self.db.execute(
            select(func.count(Lead.id)).where(
                Lead.tenant_id == tenant_id,
                Lead.created_at >= datetime.combine(seven_days_ago, datetime.min.time(), tzinfo=timezone.utc),
            )
        )

        # Plan breakdown
        plan_counts = await self.db.execute(
            select(Member.plan, func.count(Member.id))
            .where(Member.tenant_id == tenant_id, Member.status == "active")
            .group_by(Member.plan)
        )

        return {
            "segments": {
                "all_members": {"count": all_members.scalar() or 0, "description": "All active members"},
                "new_members": {"count": new_members.scalar() or 0, "description": "Joined in last 30 days"},
                "all_leads": {"count": all_leads.scalar() or 0, "description": "All leads (including unconverted)"},
                "new_leads": {"count": new_leads.scalar() or 0, "description": "Leads from last 7 days"},
            },
            "by_plan": {row[0]: row[1] for row in plan_counts.all()},
        }

    async def send_broadcast(
        self,
        tenant_id: uuid.UUID,
        template_name: str,
        segment: str,
        variables: dict,
    ) -> dict:
        """
        Send a broadcast message to a segment.

        Args:
            tenant_id: Which gym
            template_name: One of DEFAULT_BROADCAST_TEMPLATES
            segment: "all_members" | "new_members" | "all_leads" | etc.
            variables: Template variable values (offer_details, expiry, etc.)

        Returns:
            {"success": bool, "sent_to": int, "failed": int, "messages": [...]}
        """
        # Get template
        template = DEFAULT_BROADCAST_TEMPLATES.get(template_name)
        if not template:
            return {"success": False, "error": f"Unknown template: {template_name}"}

        # Load tenant
        tenant_result = await self.db.execute(
            select(Tenant).where(Tenant.id == tenant_id)
        )
        tenant = tenant_result.scalar_one_or_none()
        if not tenant:
            return {"success": False, "error": "Tenant not found"}

        # Get recipients based on segment
        recipients = await self._get_segment_recipients(tenant_id, segment)
        if not recipients:
            return {"success": True, "sent_to": 0, "message": "No recipients in this segment"}

        # Send to each recipient
        sent = 0
        failed = 0
        preview_messages = []

        for recipient in recipients[:500]:  # Max 500 per broadcast
            try:
                # Format message with recipient data + custom variables
                message = template["message"].format(
                    name=recipient.get("name", "there"),
                    gym_name=tenant.name,
                    **variables,
                )

                # Log the message
                log = MessageLog(
                    tenant_id=tenant_id,
                    recipient_phone=recipient.get("phone"),
                    channel="whatsapp",
                    direction="outbound",
                    content=message,
                    template_name=template_name,
                    delivery_status="queued",
                )
                self.db.add(log)

                # TODO: Actually send via WhatsApp Business API
                # from app.channels.whatsapp import send_whatsapp_template
                # await send_whatsapp_template(tenant, recipient["phone"], template_name, [...])

                sent += 1
                if len(preview_messages) < 3:
                    preview_messages.append({
                        "to": recipient.get("phone", ""),
                        "name": recipient.get("name", ""),
                        "message_preview": message[:100],
                    })

            except Exception as e:
                failed += 1
                logger.error(f"Broadcast send failed for {recipient.get('phone')}: {e}")

        await self.db.flush()

        logger.info(
            f"Broadcast '{template_name}' to '{segment}': "
            f"sent={sent}, failed={failed}"
        )

        return {
            "success": True,
            "template": template_name,
            "segment": segment,
            "sent_to": sent,
            "failed": failed,
            "preview": preview_messages,
        }

    async def get_broadcast_stats(self, tenant_id: uuid.UUID, days: int = 30) -> dict:
        """Get broadcast delivery statistics."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)

        # Count by template
        result = await self.db.execute(
            select(
                MessageLog.template_name,
                MessageLog.delivery_status,
                func.count(MessageLog.id),
            )
            .where(
                MessageLog.tenant_id == tenant_id,
                MessageLog.direction == "outbound",
                MessageLog.template_name.isnot(None),
                MessageLog.created_at >= cutoff,
            )
            .group_by(MessageLog.template_name, MessageLog.delivery_status)
        )
        rows = result.all()

        by_template = {}
        for template_name, status, count in rows:
            if template_name not in by_template:
                by_template[template_name] = {"total": 0, "by_status": {}}
            by_template[template_name]["total"] += count
            by_template[template_name]["by_status"][status] = count

        # Total outbound messages
        total = await self.db.execute(
            select(func.count(MessageLog.id)).where(
                MessageLog.tenant_id == tenant_id,
                MessageLog.direction == "outbound",
                MessageLog.created_at >= cutoff,
            )
        )

        return {
            "period_days": days,
            "total_messages_sent": total.scalar() or 0,
            "by_template": by_template,
        }

    def get_available_templates(self) -> list[dict]:
        """Return all available broadcast templates."""
        return [
            {"name": t["name"], "description": t["description"], "message": t["message"]}
            for t in DEFAULT_BROADCAST_TEMPLATES.values()
        ]

    async def _get_segment_recipients(
        self, tenant_id: uuid.UUID, segment: str
    ) -> list[dict]:
        """Get recipient list for a segment."""
        if segment in ("all_members", "new_members"):
            query = select(Member).where(
                Member.tenant_id == tenant_id, Member.status == "active"
            )
            if segment == "new_members":
                query = query.where(
                    Member.start_date >= date.today() - timedelta(days=30)
                )
            result = await self.db.execute(query)
            members = result.scalars().all()
            return [{"name": m.name, "phone": m.phone, "id": str(m.id)} for m in members if m.phone]

        elif segment in ("all_leads", "new_leads"):
            query = select(Lead).where(Lead.tenant_id == tenant_id)
            if segment == "new_leads":
                cutoff = datetime.combine(
                    date.today() - timedelta(days=7), datetime.min.time(), tzinfo=timezone.utc
                )
                query = query.where(Lead.created_at >= cutoff)
            result = await self.db.execute(query)
            leads = result.scalars().all()
            return [{"name": l.name or "there", "phone": l.phone, "id": str(l.id)} for l in leads if l.phone]

        return []
