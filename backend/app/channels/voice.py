"""
Voice AI Channel Handler — webhook for Vapi.ai / Bland.ai.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
HOW VOICE AI WORKS WITH VAPI.AI
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Vapi.ai handles: speech-to-text, text-to-speech, voice cloning.
Our backend provides the "brain" — same GymChatbot as text channels.

  Phone Call → Vapi (STT) → Our Webhook → GymChatbot → text → Vapi (TTS) → Caller

Vapi sends 3 types of webhook events:
  1. assistant-request  → We return AI config (system prompt, tools, voice)
  2. function-call      → AI wants to call save_lead_info or book_trial
  3. end-of-call-report → Full transcript + summary after call ends
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import logging

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks/voice", tags=["Voice AI Webhook"])


@router.post(
    "/{tenant_slug}",
    summary="Voice AI webhook (Vapi.ai)",
    description="""
    Receives call events from Vapi.ai and routes them through VoiceAIService.
    
    **Event types handled:**
    - `assistant-request`: Returns AI config when a call starts
    - `function-call`: Executes tool calls (save_lead, book_trial)
    - `end-of-call-report`: Saves call transcript and triggers follow-up
    - `transcript`: Real-time transcript logging
    
    **Will be fully implemented in Phase 3.**
    """,
)
async def receive_voice_event(
    tenant_slug: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Handle voice AI webhook events via VoiceAIService."""
    try:
        body = await request.json()
    except Exception:
        return {"status": "ok"}

    from app.services.voice_ai import VoiceAIService
    service = VoiceAIService(db)
    return await service.handle_webhook(tenant_slug, body)
