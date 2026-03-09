"""
AI Sales Assistant — objection handling + sales intelligence.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
WHAT THIS IS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

This is NOT a separate system — it's a set of BEHAVIORS injected into
the chatbot's system prompt. But we also track objections in the DB
for analytics (what stops people from joining?).

The sales assistant:
  1. Detects objections ("too expensive", "no time", "I'll think about it")
  2. Responds with trained counter-objections (configurable per gym)
  3. Tracks objection types in analytics
  4. Uses social proof, urgency, and empathy — never pushy

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
COMMON GYM OBJECTIONS + RESPONSES
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

These are stored in the DB (tenant.settings.objection_responses)
so each gym owner can customize them from the dashboard.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import uuid
import logging
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import Tenant
from app.models.lead import Lead

logger = logging.getLogger(__name__)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DEFAULT OBJECTION-RESPONSE DATABASE
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

DEFAULT_OBJECTION_RESPONSES = {
    "too_expensive": {
        "keywords": [
            "expensive", "too much", "costly", "can't afford", "budget",
            "price is high", "mehenga", "bahut zyada", "paisa nahi",
        ],
        "responses": [
            "I understand budget is important. We have flexible plans starting from just ₹{min_price}/month. Would you like to hear about our starter plan?",
            "Many of our members started with the Basic plan and upgraded later. It's a small investment in your health! Our Basic plan is ₹{min_price}/month.",
            "We also offer EMI options and quarterly plans that bring the monthly cost down significantly. Want me to share the details?",
        ],
        "strategy": "Acknowledge concern → present affordable option → reframe as investment",
    },
    "no_time": {
        "keywords": [
            "no time", "too busy", "busy schedule", "waqt nahi",
            "time nahi", "hectic", "can't fit", "schedule",
        ],
        "responses": [
            "Totally get it! That's why we're open {timings}. Even 30 minutes, 3 times a week makes a huge difference. What time works best for you?",
            "Most of our successful members are busy professionals too. They do quick 45-minute sessions. We can design a time-efficient plan just for you!",
            "What if I told you our trainers can create a 30-minute power workout that fits any schedule? Want to try one session to see?",
        ],
        "strategy": "Validate → show flexibility → offer time-efficient solution",
    },
    "thinking_about_it": {
        "keywords": [
            "think about it", "sochna hai", "let me think", "not sure",
            "maybe later", "baad mein", "consider",
        ],
        "responses": [
            "Of course, take your time! But our free trial offer is available this week. No commitment — just come see the gym and meet the trainers. What do you think?",
            "No rush at all! Just so you know, we have a free trial available. You can experience everything before deciding. Would you like to book one?",
        ],
        "strategy": "Respect decision → lower commitment (free trial) → create soft urgency",
    },
    "results_doubt": {
        "keywords": [
            "will it work", "does it help", "results", "kaam karega",
            "effective", "guarantee", "proof",
        ],
        "responses": [
            "Great question! We've helped {member_count}+ members achieve their goals. Want me to share some transformation stories from people with similar goals?",
            "Results depend on consistency, but our trainers create personalized plans that work. Many members see noticeable changes in just 4-6 weeks. Want to try a free session?",
        ],
        "strategy": "Social proof → set realistic expectations → offer trial",
    },
    "distance": {
        "keywords": [
            "far", "distance", "location", "door hai", "travel",
        ],
        "responses": [
            "We're located at {address}. Many members drive 15-20 minutes because the training quality is worth it. Would you like to visit once and see?",
            "It might seem far, but once you see the results and the atmosphere, the travel becomes part of your routine. Our trial is free — worth one visit!",
        ],
        "strategy": "Acknowledge → reframe → offer visit",
    },
    "already_have_gym": {
        "keywords": [
            "already go", "other gym", "current gym", "have membership",
            "doosra gym",
        ],
        "responses": [
            "That's great that you're already working out! What made you reach out to us? Maybe we can offer something your current gym doesn't.",
            "We'd love for you to compare! Many members switched after trying our personalized training approach. Would you like a free session to experience the difference?",
        ],
        "strategy": "Respect choice → understand motivation → differentiate",
    },
}


class SalesAssistantService:
    """
    Provides sales intelligence and objection handling data.

    This service:
    1. Builds the sales-intelligence part of the chatbot prompt
    2. Detects objections in conversations (for analytics)
    3. Returns gym-specific configured responses

    Usage:
        service = SalesAssistantService(db)

        # Get the sales addendum for the system prompt
        prompt_addon = await service.get_sales_prompt(tenant_id)

        # Detect an objection in a message
        objection = service.detect_objection("it's too expensive for me")
        # → {"type": "too_expensive", "confidence": "high"}

        # Track objection for analytics
        await service.track_objection(lead_id, "too_expensive")
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_sales_prompt(self, tenant_id: uuid.UUID) -> str:
        """
        Build the sales-intelligence portion of the system prompt.

        This gets INJECTED into the main gym receptionist prompt
        to make the chatbot sales-aware.
        """
        tenant_result = await self.db.execute(
            select(Tenant).where(Tenant.id == tenant_id)
        )
        tenant = tenant_result.scalar_one_or_none()
        if not tenant:
            return ""

        settings = tenant.settings or {}

        # Use custom objection responses if configured, else defaults
        objections = settings.get("objection_responses", DEFAULT_OBJECTION_RESPONSES)
        plans = settings.get("plans", [])
        min_price = min((p.get("price", 0) for p in plans), default=0) if plans else "N/A"

        # Build examples for the prompt
        examples = []
        for obj_type, data in objections.items():
            keywords = ", ".join(data["keywords"][:3])
            response = data["responses"][0] if data["responses"] else ""
            response = response.format(
                min_price=min_price,
                timings=settings.get("timings", "6 AM - 10 PM"),
                address=tenant.address or "our location",
                member_count=settings.get("member_count", "100"),
            )
            examples.append(
                f"  When they say '{keywords}' → {response}"
            )

        return f"""

━━━ SALES INTELLIGENCE ━━━
When handling objections, follow these guidelines:
{chr(10).join(examples)}

General sales rules:
• NEVER be pushy or aggressive. Be empathetic and helpful.
• Always acknowledge the concern FIRST before responding.
• Guide toward the FREE TRIAL — it's the lowest commitment ask.
• Use social proof: mention other members with similar situations.
• Create soft urgency: "this week's offer", "limited slots for trials".
• If they say NO clearly, respect it: "No problem! We're here whenever you're ready."
"""

    def detect_objection(self, message: str) -> Optional[dict]:
        """
        Detect if a message contains a common objection.

        Used for analytics — NOT for controlling chatbot behavior
        (the LLM handles that naturally via the prompt).

        Returns:
            {"type": "too_expensive", "confidence": "high"} or None
        """
        message_lower = message.lower()

        for obj_type, data in DEFAULT_OBJECTION_RESPONSES.items():
            matches = [kw for kw in data["keywords"] if kw in message_lower]
            if matches:
                confidence = "high" if len(matches) >= 2 else "medium"
                return {
                    "type": obj_type,
                    "confidence": confidence,
                    "matched_keywords": matches,
                }

        return None

    async def track_objection(
        self,
        lead_id: uuid.UUID,
        objection_type: str,
    ):
        """
        Record an objection in the lead's data for analytics.

        The CRM dashboard shows:
          - Most common objections across all leads
          - Conversion rate per objection type
          - Which objection responses work best
        """
        result = await self.db.execute(select(Lead).where(Lead.id == lead_id))
        lead = result.scalar_one_or_none()
        if not lead:
            return

        data = lead.data or {}
        if "objections" not in data:
            data["objections"] = []
        data["objections"].append(objection_type)
        lead.data = data
        await self.db.flush()

        logger.info(f"Objection tracked for lead {lead_id}: {objection_type}")

    async def get_objection_analytics(self, tenant_id: uuid.UUID) -> dict:
        """
        Get objection analytics for the dashboard.

        Returns:
            {
                "total_objections": 45,
                "by_type": {"too_expensive": 20, "no_time": 12, ...},
                "most_common": "too_expensive",
            }
        """
        result = await self.db.execute(
            select(Lead).where(Lead.tenant_id == tenant_id)
        )
        leads = result.scalars().all()

        objection_counts = {}
        total = 0

        for lead in leads:
            data = lead.data or {}
            for obj in data.get("objections", []):
                objection_counts[obj] = objection_counts.get(obj, 0) + 1
                total += 1

        most_common = max(objection_counts, key=objection_counts.get) if objection_counts else None

        return {
            "total_objections": total,
            "by_type": objection_counts,
            "most_common": most_common,
        }
