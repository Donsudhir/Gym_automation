"""
Diet & Workout Plan Generator — AI-powered personalized fitness plans.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
THE VALUE PROPOSITION
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Most gyms give GENERIC plans. We give PERSONALIZED plans instantly.
This creates a "wow" moment for leads:

  Lead: "I want to lose weight"
  AI: *saves info* → *generates custom diet + workout plan*
  AI: "Here's your personalized 7-day plan! 🏋️"
  Lead: "Wow, this is amazing" (emotional hook → higher conversion)

The plan uses the lead's actual data (age, weight, goal, experience)
to create something that feels tailored — even though it's AI-generated.
The trainer can review/edit later in the dashboard.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import uuid
import logging
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm_client import llm_client
from app.ai.prompts import build_diet_plan_prompt, build_workout_plan_prompt
from app.models.lead import Lead
from app.models.tenant import Tenant

logger = logging.getLogger(__name__)


class PlanGenerator:
    """
    Generates personalized diet and workout plans using AI.

    Usage:
        generator = PlanGenerator(db)
        diet = await generator.generate_diet_plan(lead_id, tenant_id)
        workout = await generator.generate_workout_plan(lead_id, tenant_id)
        combo = await generator.generate_starter_pack(lead_id, tenant_id)
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def generate_diet_plan(
        self,
        lead_id: uuid.UUID,
        tenant_id: uuid.UUID,
        days: int = 7,
        diet_preference: str = "no restrictions",
    ) -> dict:
        """
        Generate a personalized diet plan.

        Args:
            lead_id: Lead to generate plan for
            tenant_id: Which gym
            days: Number of days (default 7)
            diet_preference: "vegetarian", "non-veg", "vegan", etc.

        Returns:
            {"success": bool, "plan": str, "lead_name": str}
        """
        lead, tenant = await self._load_lead_and_tenant(lead_id, tenant_id)
        if not lead:
            return {"success": False, "error": "Lead not found"}

        lead_data = lead.data or {}
        lead_data["plan_days"] = days
        lead_data["diet_preference"] = diet_preference

        system_prompt, user_msg = build_diet_plan_prompt(
            tenant_name=tenant.name if tenant else "the Gym",
            lead_data=lead_data,
        )

        try:
            plan = await llm_client.generate_structured(
                system_prompt=system_prompt,
                user_message=user_msg,
            )

            # Store the plan in lead data for trainer review
            lead_data["diet_plan"] = plan
            lead_data["diet_plan_generated"] = True
            lead.data = lead_data
            await self.db.flush()

            logger.info(f"Diet plan generated for lead {lead_id}")

            return {
                "success": True,
                "plan": plan,
                "lead_name": lead.name or "there",
                "days": days,
            }

        except Exception as e:
            logger.error(f"Diet plan generation failed: {e}")
            return {"success": False, "error": str(e)}

    async def generate_workout_plan(
        self,
        lead_id: uuid.UUID,
        tenant_id: uuid.UUID,
        days: int = 4,
    ) -> dict:
        """
        Generate a personalized workout plan.

        Args:
            lead_id: Lead to generate plan for
            tenant_id: Which gym
            days: Number of training days (default 4)

        Returns:
            {"success": bool, "plan": str, "lead_name": str}
        """
        lead, tenant = await self._load_lead_and_tenant(lead_id, tenant_id)
        if not lead:
            return {"success": False, "error": "Lead not found"}

        lead_data = lead.data or {}
        lead_data["plan_days"] = days

        system_prompt, user_msg = build_workout_plan_prompt(
            tenant_name=tenant.name if tenant else "the Gym",
            lead_data=lead_data,
        )

        try:
            plan = await llm_client.generate_structured(
                system_prompt=system_prompt,
                user_message=user_msg,
            )

            # Store the plan
            lead_data["workout_plan"] = plan
            lead_data["workout_plan_generated"] = True
            lead.data = lead_data
            await self.db.flush()

            logger.info(f"Workout plan generated for lead {lead_id}")

            return {
                "success": True,
                "plan": plan,
                "lead_name": lead.name or "there",
                "days": days,
            }

        except Exception as e:
            logger.error(f"Workout plan generation failed: {e}")
            return {"success": False, "error": str(e)}

    async def generate_starter_pack(
        self,
        lead_id: uuid.UUID,
        tenant_id: uuid.UUID,
    ) -> dict:
        """
        Generate both diet + workout plan as a "starter pack".

        This is the WOW moment — send right after lead captures their info.
        Creates a strong emotional hook that drives trial bookings.

        Returns:
            {"success": bool, "diet_plan": str, "workout_plan": str}
        """
        diet_result = await self.generate_diet_plan(lead_id, tenant_id)
        workout_result = await self.generate_workout_plan(lead_id, tenant_id)

        return {
            "success": diet_result["success"] and workout_result["success"],
            "diet_plan": diet_result.get("plan", ""),
            "workout_plan": workout_result.get("plan", ""),
            "lead_name": diet_result.get("lead_name", ""),
        }

    async def _load_lead_and_tenant(
        self, lead_id: uuid.UUID, tenant_id: uuid.UUID
    ) -> tuple:
        """Load lead and tenant from DB."""
        lead_result = await self.db.execute(
            select(Lead).where(Lead.id == lead_id, Lead.tenant_id == tenant_id)
        )
        lead = lead_result.scalar_one_or_none()

        tenant_result = await self.db.execute(
            select(Tenant).where(Tenant.id == tenant_id)
        )
        tenant = tenant_result.scalar_one_or_none()

        return lead, tenant
