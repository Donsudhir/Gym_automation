"""
AI Body Transformation Prediction — show leads what they COULD look like.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
THE PSYCHOLOGY
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

This is the BIGGEST "wow" feature. Show leads a realistic AI-generated
image of their potential transformed body. This creates:
  - Emotional investment ("I can actually see myself looking fit!")
  - Urgency ("I want to start NOW to get there")
  - Shareability (leads show friends → free marketing)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
HOW IT WORKS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  1. Lead sends a body photo via WhatsApp (or uploads on web)
  2. We upload the photo to S3/R2 storage
  3. We call Replicate API with:
     - The photo
     - A transformation prompt based on their goal
  4. Replicate generates a "transformed" version using img2img
  5. We save both images (before/after) to the lead's profile
  6. We send the transformed image back with a motivational message
  7. ⚠️ ALWAYS include disclaimer: "AI prediction, not a guarantee"

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
REPLICATE API
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Replicate.com hosts AI models as APIs. We use image-to-image models
that can transform body shape while preserving the person's identity,
pose, and clothing. Cost: ~₹5-15 per image.

Models to consider:
  - stability-ai/sdxl (general purpose, good quality)
  - img2img pipelines with ControlNet for pose preservation

For now we build the service with a pluggable model interface.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import uuid
import logging
from typing import Optional

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.lead import Lead
from app.models.member import Member

logger = logging.getLogger(__name__)

# Transformation prompts based on goal
TRANSFORMATION_PROMPTS = {
    "weight loss": (
        "Transform this person to look fit, lean, and toned after 6 months "
        "of consistent gym training and healthy eating. Reduce body fat, "
        "show visible muscle definition. Keep the same person, face, pose, "
        "and clothing. Natural and realistic result."
    ),
    "muscle gain": (
        "Transform this person to look muscular and well-built after 6 months "
        "of weight training. Add visible muscle mass, broader shoulders, "
        "defined arms and chest. Keep the same person, face, pose, "
        "and clothing. Natural and realistic result."
    ),
    "general fitness": (
        "Transform this person to look healthy, fit, and athletic after "
        "6 months of regular exercise. Improve posture, add lean muscle, "
        "reduce any excess weight. Keep the same person, face, pose, "
        "and clothing. Natural and realistic result."
    ),
}

DISCLAIMER = (
    "⚠️ This is an AI-generated prediction of potential results. "
    "Actual results vary based on individual factors, consistency, "
    "diet, and training program. This is NOT a guarantee."
)


class BodyTransformService:
    """
    Generates AI body transformation predictions.

    Usage:
        service = BodyTransformService(db)
        result = await service.generate_transformation(
            image_url="https://storage.com/photo.jpg",
            goal="weight loss",
            lead_id=lead.id,
        )
    """

    def __init__(self, db: AsyncSession, replicate_api_token: str = ""):
        self.db = db
        self.replicate_token = replicate_api_token

    async def generate_transformation(
        self,
        image_url: str,
        goal: str = "general fitness",
        lead_id: Optional[uuid.UUID] = None,
        member_id: Optional[uuid.UUID] = None,
    ) -> dict:
        """
        Generate a body transformation prediction from a photo.

        Args:
            image_url: URL of the original body photo (in S3/R2)
            goal: Fitness goal ("weight loss", "muscle gain", "general fitness")
            lead_id: Lead to associate the images with
            member_id: Member to associate the images with

        Returns:
            {
                "success": bool,
                "original_url": str,
                "transformed_url": str,
                "goal": str,
                "disclaimer": str,
                "message": str,
            }
        """
        prompt = TRANSFORMATION_PROMPTS.get(goal, TRANSFORMATION_PROMPTS["general fitness"])

        logger.info(f"Generating body transformation for goal='{goal}'")

        if not self.replicate_token:
            # Return a mock result for development
            logger.warning("Replicate API token not configured — returning mock result")
            return {
                "success": True,
                "original_url": image_url,
                "transformed_url": image_url,  # Same image as placeholder
                "goal": goal,
                "disclaimer": DISCLAIMER,
                "message": (
                    "Here's a preview of your potential transformation! 💪\n\n"
                    f"Goal: {goal.title()}\n"
                    f"Timeline: 6 months of consistent training\n\n"
                    f"{DISCLAIMER}\n\n"
                    "Ready to start your journey? Book a free trial!"
                ),
                "mock": True,  # Flag that this is a mock
            }

        try:
            # Call Replicate API
            transformed_url = await self._call_replicate(image_url, prompt)

            if not transformed_url:
                return {"success": False, "error": "Transformation generation failed"}

            # Save to lead/member profile
            if lead_id:
                await self._save_to_lead(lead_id, image_url, transformed_url)
            if member_id:
                await self._save_to_member(member_id, image_url, transformed_url)

            return {
                "success": True,
                "original_url": image_url,
                "transformed_url": transformed_url,
                "goal": goal,
                "disclaimer": DISCLAIMER,
                "message": (
                    "Here's a preview of your potential transformation! 💪\n\n"
                    f"Goal: {goal.title()}\n"
                    f"Timeline: 6 months of consistent training\n\n"
                    f"{DISCLAIMER}\n\n"
                    "Ready to start your journey? Book a free trial!"
                ),
            }

        except Exception as e:
            logger.error(f"Body transformation failed: {e}")
            return {"success": False, "error": str(e)}

    async def _call_replicate(self, image_url: str, prompt: str) -> Optional[str]:
        """
        Call Replicate API to generate the transformed image.

        Uses the SDXL img2img pipeline for body transformation.

        Replicate API flow:
          1. POST /predictions → creates a prediction (async)
          2. Poll GET /predictions/{id} until status = "succeeded"
          3. Get the output URL from the result
        """
        headers = {
            "Authorization": f"Token {self.replicate_token}",
            "Content-Type": "application/json",
        }

        # Using stability-ai/sdxl img2img
        payload = {
            "version": "39ed52f2a78e934b3ba6e2a89f5b1c712de7dfea535525255b1aa35c5565e08b",
            "input": {
                "image": image_url,
                "prompt": prompt,
                "negative_prompt": "deformed, blurry, bad anatomy, unrealistic, cartoon",
                "strength": 0.45,  # How much to change (0=nothing, 1=completely new)
                "guidance_scale": 7.5,
                "num_inference_steps": 30,
            },
        }

        async with httpx.AsyncClient() as client:
            # Create prediction
            response = await client.post(
                "https://api.replicate.com/v1/predictions",
                json=payload,
                headers=headers,
                timeout=15,
            )

            if response.status_code != 201:
                logger.error(f"Replicate create failed: {response.text}")
                return None

            prediction = response.json()
            prediction_url = prediction.get("urls", {}).get("get", "")

            # Poll for completion (max 60 seconds)
            import asyncio
            for _ in range(30):  # 30 polls × 2s = 60s max
                await asyncio.sleep(2)

                poll_response = await client.get(prediction_url, headers=headers, timeout=10)
                poll_data = poll_response.json()
                status = poll_data.get("status", "")

                if status == "succeeded":
                    output = poll_data.get("output", [])
                    if output:
                        return output[0] if isinstance(output, list) else output
                    return None

                elif status == "failed":
                    logger.error(f"Replicate prediction failed: {poll_data.get('error')}")
                    return None

        logger.error("Replicate prediction timed out")
        return None

    async def _save_to_lead(
        self, lead_id: uuid.UUID, original_url: str, transformed_url: str
    ):
        """Save transformation images to lead's data."""
        result = await self.db.execute(select(Lead).where(Lead.id == lead_id))
        lead = result.scalar_one_or_none()
        if lead:
            data = lead.data or {}
            data["body_transform"] = {
                "original_url": original_url,
                "transformed_url": transformed_url,
                "generated_at": str(datetime.now(timezone.utc)),
            }
            lead.data = data
            await self.db.flush()

    async def _save_to_member(
        self, member_id: uuid.UUID, original_url: str, transformed_url: str
    ):
        """Save transformation images to member's data."""
        result = await self.db.execute(select(Member).where(Member.id == member_id))
        member = result.scalar_one_or_none()
        if member:
            data = member.data or {}
            if "body_transforms" not in data:
                data["body_transforms"] = []
            data["body_transforms"].append({
                "original_url": original_url,
                "transformed_url": transformed_url,
                "generated_at": str(datetime.now(timezone.utc)),
            })
            member.data = data
            await self.db.flush()


# Need the import for _save_to_lead
from datetime import datetime, timezone
