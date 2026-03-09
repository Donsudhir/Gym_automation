"""
WhatsApp Channel Handler — webhook for Meta Cloud API / WATI.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
HOW WHATSAPP BUSINESS API WORKS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

WhatsApp Business API is a PUSH-based system:

  1. SETUP: You register a WhatsApp Business number with Meta
  2. WEBHOOK: You give Meta a URL (our endpoint) to POST messages to
  3. INCOMING: When someone messages the business number, Meta sends
     a POST request to your webhook with the message data
  4. RESPONSE: Your server processes the message, then calls Meta's
     API to SEND a reply back to the user

  ┌──────────────┐     ┌──────────────┐     ┌──────────────────┐
  │ User sends   │────►│ Meta servers │────►│ Our Webhook      │
  │ WhatsApp msg │     │ (cloud API)  │     │ POST /webhooks/  │
  │              │     │              │     │ whatsapp/{slug}  │
  └──────────────┘     └──────┬───────┘     └────────┬─────────┘
                              │                       │
                              │                       │ Process with
                              │                       │ GymChatbot
                              │                       │
                              │     ┌─────────────────▼──────────┐
                              │◄────│ Our server sends response  │
                              │     │ via Meta Graph API          │
                              │     └────────────────────────────┘
                              │
                     ┌────────▼────────┐
                     │ User receives   │
                     │ reply on        │
                     │ WhatsApp        │
                     └─────────────────┘

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
WEBHOOK VERIFICATION
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

When you first set up the webhook in Meta's dashboard, Meta sends a
GET request with a challenge token. You must respond with the token
to prove you control the endpoint. This is the verify_webhook() endpoint.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
MESSAGE FORMAT (from Meta)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Meta sends a JSON payload like this:
{
  "object": "whatsapp_business_account",
  "entry": [{
    "changes": [{
      "value": {
        "messaging_product": "whatsapp",
        "metadata": {"phone_number_id": "123456"},
        "contacts": [{"profile": {"name": "Rahul"}, "wa_id": "919876543210"}],
        "messages": [{
          "from": "919876543210",
          "id": "wamid.xxx",
          "timestamp": "1234567890",
          "type": "text",
          "text": {"body": "Hi, what are your timings?"}
        }]
      }
    }]
  }]
}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import logging
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.ai.chatbot import process_message
from app.models.tenant import Tenant
from app.models.message_log import MessageLog

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks/whatsapp", tags=["WhatsApp Webhook"])


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# WEBHOOK VERIFICATION (GET) — Called once when setting up in Meta dashboard
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get(
    "/{tenant_slug}",
    summary="WhatsApp webhook verification",
    description="""
    Meta calls this endpoint when you register the webhook URL.
    It sends a challenge token that we must echo back to verify ownership.
    
    **You'll set this URL in Meta's WhatsApp Business dashboard:**
    `https://yourapi.com/api/v1/webhooks/whatsapp/fitzone`
    """,
)
async def verify_webhook(
    tenant_slug: str,
    mode: str = Query(None, alias="hub.mode"),
    token: str = Query(None, alias="hub.verify_token"),
    challenge: str = Query(None, alias="hub.challenge"),
):
    """
    Meta sends: GET /webhooks/whatsapp/{slug}?hub.mode=subscribe&hub.verify_token=xxx&hub.challenge=yyy
    We validate the verify_token and return the challenge.
    """
    if mode == "subscribe" and token == settings.WHATSAPP_VERIFY_TOKEN:
        logger.info(f"WhatsApp webhook verified for tenant: {tenant_slug}")
        return int(challenge)  # Meta expects the challenge as a plain number

    logger.warning(f"WhatsApp webhook verification FAILED for {tenant_slug}. Token mismatch.")
    raise HTTPException(status_code=403, detail="Verification failed")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# INCOMING MESSAGE HANDLER (POST) — Called every time someone messages
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.post(
    "/{tenant_slug}",
    summary="Receive WhatsApp messages",
    description="""
    Meta POSTs every incoming WhatsApp message to this endpoint.
    
    **Processing flow:**
    1. Parse the Meta webhook payload
    2. Extract sender phone, name, and message text
    3. Look up the tenant by slug
    4. Send message through the AI chatbot
    5. Send the AI's response back via WhatsApp API
    6. Log the message exchange
    
    **Returns 200 immediately** — Meta requires a fast response.
    AI processing happens but we respond 200 first to avoid Meta retries.
    """,
)
async def receive_message(
    tenant_slug: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Handle an incoming WhatsApp message.

    ⚠️ IMPORTANT: Always return 200, even on errors!
    If we return 4xx/5xx, Meta will retry the webhook repeatedly,
    causing duplicate message processing.
    """
    try:
        body = await request.json()
    except Exception:
        return {"status": "ok"}  # Invalid JSON — ignore silently

    # ── Parse Meta's webhook payload ──
    parsed = _parse_whatsapp_payload(body)
    if not parsed:
        return {"status": "ok"}  # Not a message event (could be status update)

    sender_phone = parsed["sender_phone"]
    sender_name = parsed["sender_name"]
    message_text = parsed["message_text"]
    message_id = parsed["message_id"]

    logger.info(
        f"WhatsApp message from {sender_phone} ({sender_name}) "
        f"to tenant '{tenant_slug}': {message_text[:50]}..."
    )

    # ── Look up tenant ──
    result = await db.execute(
        select(Tenant).where(Tenant.slug == tenant_slug, Tenant.is_active == True)
    )
    tenant = result.scalar_one_or_none()

    if not tenant:
        logger.warning(f"WhatsApp message for unknown tenant: {tenant_slug}")
        return {"status": "ok"}

    # ── Log incoming message ──
    incoming_log = MessageLog(
        tenant_id=tenant.id,
        recipient_phone=sender_phone,
        channel="whatsapp",
        direction="inbound",
        content=message_text,
        external_message_id=message_id,
        delivery_status="delivered",
    )
    db.add(incoming_log)

    # ── Process through AI chatbot ──
    result = await process_message(
        db=db,
        tenant_id=tenant.id,
        channel="whatsapp",
        external_id=sender_phone,
        message=message_text,
        sender_name=sender_name,
    )

    ai_reply = result.get("reply", "")

    # ── Send reply via WhatsApp API ──
    sent = await _send_whatsapp_message(
        tenant=tenant,
        to_phone=sender_phone,
        message=ai_reply,
    )

    # ── Log outgoing message ──
    outgoing_log = MessageLog(
        tenant_id=tenant.id,
        recipient_phone=sender_phone,
        channel="whatsapp",
        direction="outbound",
        content=ai_reply,
        delivery_status="sent" if sent else "failed",
    )
    db.add(outgoing_log)

    return {"status": "ok"}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PRIVATE HELPERS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _parse_whatsapp_payload(body: dict) -> Optional[dict]:
    """
    Parse Meta's webhook payload and extract the message details.

    Returns None if this isn't a text message event (could be a status
    update, read receipt, etc. — we ignore those for now).

    💡 LEARNING: Meta's payload is deeply nested. We navigate safely
       using .get() chains to avoid KeyError on unexpected payloads.
    """
    try:
        entry = body.get("entry", [{}])[0]
        changes = entry.get("changes", [{}])[0]
        value = changes.get("value", {})

        # Check if this is a message (not a status update)
        messages = value.get("messages")
        if not messages:
            return None

        message = messages[0]

        # We only handle text messages for now
        # (Later: handle images, audio, documents for progress tracking)
        if message.get("type") != "text":
            logger.debug(f"Ignoring non-text message type: {message.get('type')}")
            return None

        # Extract contact info
        contacts = value.get("contacts", [{}])
        sender_name = contacts[0].get("profile", {}).get("name", "") if contacts else ""

        return {
            "sender_phone": message.get("from", ""),
            "sender_name": sender_name,
            "message_text": message.get("text", {}).get("body", ""),
            "message_id": message.get("id", ""),
            "timestamp": message.get("timestamp", ""),
        }

    except (IndexError, KeyError, TypeError) as e:
        logger.error(f"Failed to parse WhatsApp payload: {e}")
        return None


async def _send_whatsapp_message(
    tenant: Tenant,
    to_phone: str,
    message: str,
) -> bool:
    """
    Send a text message via WhatsApp Business API.

    Uses Meta's Cloud API:
    POST https://graph.facebook.com/v18.0/{phone_number_id}/messages

    Args:
        tenant: Tenant with whatsapp_phone_id and whatsapp_token configured
        to_phone: Recipient phone number (e.g., "919876543210")
        message: Text message to send

    Returns:
        True if sent successfully, False otherwise

    💡 NOTE: In development, this will fail silently if WhatsApp isn't configured.
       That's fine — we still log the message. Configure in production.
    """
    phone_id = tenant.whatsapp_phone_id
    token = tenant.whatsapp_token

    if not phone_id or not token:
        logger.debug(
            f"WhatsApp not configured for tenant {tenant.slug}. "
            f"Message logged but not sent: {message[:50]}..."
        )
        return False

    url = f"https://graph.facebook.com/v18.0/{phone_id}/messages"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to_phone,
        "type": "text",
        "text": {"body": message},
    }

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=payload, headers=headers, timeout=10)

        if response.status_code == 200:
            logger.info(f"WhatsApp message sent to {to_phone}")
            return True
        else:
            logger.error(
                f"WhatsApp send failed: {response.status_code} — {response.text}"
            )
            return False

    except Exception as e:
        logger.error(f"WhatsApp send error: {e}")
        return False


async def send_whatsapp_template(
    tenant: Tenant,
    to_phone: str,
    template_name: str,
    template_params: Optional[list] = None,
    language: str = "en",
) -> bool:
    """
    Send a pre-approved WhatsApp template message.

    💡 LEARNING: WhatsApp has 2 types of messages:
       1. SESSION messages: free, within 24-hour window after user messages you
       2. TEMPLATE messages: paid, can be sent anytime BUT must be pre-approved by Meta

       Templates are used for: follow-ups, reminders, promotions
       They have placeholders like "Hi {{1}}, your trial is on {{2}}"

    Args:
        tenant: Tenant with WhatsApp config
        to_phone: Recipient phone
        template_name: Name of the pre-approved template
        template_params: List of parameter values for placeholders
        language: Template language code

    Returns:
        True if sent successfully
    """
    phone_id = tenant.whatsapp_phone_id
    token = tenant.whatsapp_token

    if not phone_id or not token:
        logger.debug(f"WhatsApp not configured for tenant {tenant.slug}")
        return False

    url = f"https://graph.facebook.com/v18.0/{phone_id}/messages"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    # Build template component with parameters
    components = []
    if template_params:
        components.append({
            "type": "body",
            "parameters": [
                {"type": "text", "text": str(p)} for p in template_params
            ],
        })

    payload = {
        "messaging_product": "whatsapp",
        "to": to_phone,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": language},
            "components": components,
        },
    }

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=payload, headers=headers, timeout=10)

        if response.status_code == 200:
            logger.info(f"WhatsApp template '{template_name}' sent to {to_phone}")
            return True
        else:
            logger.error(f"WhatsApp template send failed: {response.status_code}")
            return False

    except Exception as e:
        logger.error(f"WhatsApp template send error: {e}")
        return False
