"""
Instagram Channel Handler — webhook for Meta Graph API + ManyChat.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
INSTAGRAM DM ARCHITECTURE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Instagram DM automation works in TWO ways:

  METHOD 1: ManyChat (Recommended for starters)
  ─────────────────────────────────────────────
  ManyChat handles the Instagram API complexity for you:
  - Comment triggers → auto-DM
  - Story Reply automation
  - DM flow builder (buttons, quick replies)
  - For deeper AI: ManyChat → webhook → our API → AI response → ManyChat sends

  METHOD 2: Direct Meta Graph API (Advanced)
  ─────────────────────────────────────────────
  - Direct webhook from Meta for Instagram DMs
  - Full control but more complex setup
  - Same webhook verification as WhatsApp
  - Requires Instagram Business account connected to Facebook Page

  We support BOTH methods. This file handles:
  - ManyChat webhook integration (primary)
  - Direct Meta Instagram webhook (secondary)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
MANYCHAT WEBHOOK FLOW
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  User comments "price" on gym's IG post
    │
    ▼
  ManyChat detects keyword
    │
    ▼
  ManyChat auto-replies in DM with intro
    │
    ▼
  User replies in DM
    │
    ▼
  ManyChat sends webhook to our API ──────────────── POST /webhooks/instagram/{slug}/manychat
    │                                                     │
    ▼                                                     ▼
  Our API processes with AI chatbot              Returns AI response JSON
    │
    ▼
  ManyChat sends AI response as DM to user

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.ai.chatbot import process_message
from app.models.tenant import Tenant
from app.models.message_log import MessageLog

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks/instagram", tags=["Instagram Webhook"])


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# MANYCHAT WEBHOOK — Receives messages forwarded from ManyChat
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class ManyChatWebhookPayload(BaseModel):
    """
    Payload sent by ManyChat when forwarding a user message to our API.

    ManyChat's "External Request" action sends data in this format.
    You configure this in ManyChat's flow builder → Action → External Request.

    💡 SETUP IN MANYCHAT:
       1. Create a new Flow
       2. Add trigger: "User sends message" or "Keyword trigger"
       3. Add action: "External Request" (POST)
       4. URL: https://yourapi.com/api/v1/webhooks/instagram/{tenant_slug}/manychat
       5. Body: Map the fields below from ManyChat variables
    """
    user_id: str = Field(..., description="ManyChat subscriber ID or Instagram user ID")
    user_name: str = Field("", description="Instagram username")
    user_full_name: str = Field("", description="User's full name from IG profile")
    message: str = Field(..., description="The message text from the user")
    phone: Optional[str] = Field(None, description="Phone if collected by ManyChat")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "user_id": "ig_12345678",
                    "user_name": "rahul_fit",
                    "user_full_name": "Rahul Kumar",
                    "message": "What are your plans and prices?",
                    "phone": None,
                }
            ]
        }
    }


class ManyChatResponse(BaseModel):
    """
    Response format that ManyChat expects.

    ManyChat reads the 'reply' field and sends it as a DM to the user.
    You can also include 'buttons' for quick reply options.
    """
    reply: str = Field(..., description="Text to send back to the user")
    lead_id: Optional[str] = Field(None, description="Our internal lead ID")
    buttons: Optional[list] = Field(None, description="Quick reply buttons")


@router.post(
    "/{tenant_slug}/manychat",
    response_model=ManyChatResponse,
    summary="ManyChat webhook for Instagram DMs",
    description="""
    Receives messages from ManyChat and returns AI responses.
    
    **ManyChat Flow:**
    1. User sends DM / triggers keyword on Instagram
    2. ManyChat captures the message
    3. ManyChat sends POST to this endpoint
    4. We process with AI chatbot
    5. We return the AI response
    6. ManyChat sends it as a DM
    """,
)
async def manychat_webhook(
    tenant_slug: str,
    payload: ManyChatWebhookPayload,
    db: AsyncSession = Depends(get_db),
) -> ManyChatResponse:
    """Handle incoming Instagram DM forwarded from ManyChat."""

    # Look up tenant
    result = await db.execute(
        select(Tenant).where(Tenant.slug == tenant_slug, Tenant.is_active == True)
    )
    tenant = result.scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=404, detail="Gym not found")

    logger.info(
        f"Instagram DM via ManyChat: {payload.user_full_name} (@{payload.user_name}) "
        f"to '{tenant_slug}': {payload.message[:50]}..."
    )

    # Log incoming message
    incoming_log = MessageLog(
        tenant_id=tenant.id,
        recipient_phone=payload.phone,
        channel="instagram",
        direction="inbound",
        content=payload.message,
        external_message_id=payload.user_id,
        delivery_status="delivered",
    )
    db.add(incoming_log)

    # Process through AI chatbot
    chat_result = await process_message(
        db=db,
        tenant_id=tenant.id,
        channel="instagram",
        external_id=f"ig_{payload.user_id}",
        message=payload.message,
        sender_name=payload.user_full_name or payload.user_name,
    )

    ai_reply = chat_result.get("reply", "")

    # Log outgoing message
    outgoing_log = MessageLog(
        tenant_id=tenant.id,
        channel="instagram",
        direction="outbound",
        content=ai_reply,
        external_message_id=payload.user_id,
        delivery_status="sent",
    )
    db.add(outgoing_log)

    return ManyChatResponse(
        reply=ai_reply,
        lead_id=chat_result.get("lead_id"),
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DIRECT META INSTAGRAM WEBHOOK (Optional — for advanced setup)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get(
    "/{tenant_slug}",
    summary="Instagram webhook verification",
    description="Same verification flow as WhatsApp — Meta sends a challenge.",
)
async def verify_instagram_webhook(
    tenant_slug: str,
    mode: str = Query(None, alias="hub.mode"),
    token: str = Query(None, alias="hub.verify_token"),
    challenge: str = Query(None, alias="hub.challenge"),
):
    """Verify webhook for direct Meta Graph API integration."""
    if mode == "subscribe" and token == settings.INSTAGRAM_VERIFY_TOKEN:
        logger.info(f"Instagram webhook verified for tenant: {tenant_slug}")
        return int(challenge)

    raise HTTPException(status_code=403, detail="Verification failed")


@router.post(
    "/{tenant_slug}",
    summary="Receive direct Instagram DM messages",
    description="""
    Direct Meta Graph API webhook for Instagram DMs.
    Similar to WhatsApp webhook but with Instagram-specific payload format.
    
    Use this if you want deeper control than ManyChat provides.
    """,
)
async def receive_instagram_message(
    tenant_slug: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Handle direct Instagram DM via Meta Graph API."""
    try:
        body = await request.json()
    except Exception:
        return {"status": "ok"}

    # Parse Instagram webhook payload
    parsed = _parse_instagram_payload(body)
    if not parsed:
        return {"status": "ok"}

    sender_id = parsed["sender_id"]
    message_text = parsed["message_text"]

    logger.info(f"Direct Instagram DM from {sender_id} to tenant '{tenant_slug}'")

    # Look up tenant
    result = await db.execute(
        select(Tenant).where(Tenant.slug == tenant_slug, Tenant.is_active == True)
    )
    tenant = result.scalar_one_or_none()
    if not tenant:
        return {"status": "ok"}

    # Process through chatbot
    chat_result = await process_message(
        db=db,
        tenant_id=tenant.id,
        channel="instagram",
        external_id=f"ig_{sender_id}",
        message=message_text,
    )

    # TODO: Send reply via Instagram Graph API (requires page access token)
    # For now, the reply is logged but not sent via IG directly.
    # Use ManyChat for the actual sending.

    return {"status": "ok"}


def _parse_instagram_payload(body: dict) -> Optional[dict]:
    """
    Parse Meta's Instagram webhook payload.

    Instagram DM webhook format:
    {
      "object": "instagram",
      "entry": [{
        "messaging": [{
          "sender": {"id": "123456"},
          "recipient": {"id": "789012"},
          "message": {"mid": "xxx", "text": "Hello"}
        }]
      }]
    }
    """
    try:
        if body.get("object") != "instagram":
            return None

        entry = body.get("entry", [{}])[0]
        messaging = entry.get("messaging", [{}])[0]

        message = messaging.get("message", {})
        if not message.get("text"):
            return None

        return {
            "sender_id": messaging.get("sender", {}).get("id", ""),
            "message_text": message.get("text", ""),
            "message_id": message.get("mid", ""),
        }

    except (IndexError, KeyError, TypeError) as e:
        logger.error(f"Failed to parse Instagram payload: {e}")
        return None
