"""
Voice AI Service — Vapi.ai integration for phone-based AI receptionist.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
HOW VOICE AI WORKS WITH VAPI.AI
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Vapi.ai is a Voice AI platform that handles the hard parts:
  - Speech-to-text (what the caller says → text)
  - Text-to-speech (our text response → spoken audio)
  - Voice cloning (gym owner's voice!)
  - Phone number management (Twilio integration)

OUR ROLE:
  We provide the "brain" — Vapi sends us transcribed text,
  we process it through the SAME GymChatbot brain (app/ai/chatbot.py),
  and return a text response that Vapi converts to speech.

  Phone Call → Vapi (STT) → Our Webhook (text) → GymChatbot → text → Vapi (TTS) → Caller hears response

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
VAPI WEBHOOK EVENTS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Vapi sends these events to our webhook:

  1. assistant-request  → Vapi asks us for the AI config when a call starts
  2. function-call      → AI wants to call a tool (save_lead, book_trial)
  3. end-of-call-report → Call ended, here's the full transcript + summary

We handle all three to provide a seamless voice experience.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
SETUP STEPS (for each gym client)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. Create a Vapi account (https://vapi.ai)
2. Get API key → store in tenant settings
3. Create a phone number via Vapi dashboard
4. Configure webhook URL: POST /api/v1/webhooks/voice/{tenant_slug}
5. (Optional) Upload gym owner's voice sample for cloning
6. Vapi handles everything else — calls route to our webhook

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import uuid
import logging
from datetime import datetime, timezone
from typing import Optional

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.prompts import build_system_prompt, CHATBOT_TOOLS
from app.ai.chatbot import process_message
from app.models.tenant import Tenant

logger = logging.getLogger(__name__)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DB MODEL for Call Records (stored in a new table)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# Call records are stored inline as JSONB in the conversations table
# with channel="voice" — no new table needed.


class VoiceAIService:
    """
    Handles Vapi.ai webhook events and manages voice AI interactions.

    Usage:
        service = VoiceAIService(db)

        # Handle incoming Vapi webhook
        response = await service.handle_webhook(tenant_slug, event_type, payload)

        # Create a Vapi assistant configuration for a gym
        config = await service.get_assistant_config(tenant_id)
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def handle_webhook(
        self,
        tenant_slug: str,
        payload: dict,
    ) -> dict:
        """
        Process a Vapi.ai webhook event.

        Vapi sends different event types we need to handle:

        Args:
            tenant_slug: Which gym this call belongs to
            payload: The full Vapi webhook JSON payload

        Returns:
            dict response that Vapi expects for each event type
        """
        event_type = payload.get("message", {}).get("type", "")

        logger.info(f"Voice AI event for '{tenant_slug}': {event_type}")

        if event_type == "assistant-request":
            return await self._handle_assistant_request(tenant_slug, payload)

        elif event_type == "function-call":
            return await self._handle_function_call(tenant_slug, payload)

        elif event_type == "end-of-call-report":
            return await self._handle_end_of_call(tenant_slug, payload)

        elif event_type == "transcript":
            # Real-time transcript — just log it, no response needed
            transcript = payload.get("message", {}).get("transcript", "")
            logger.debug(f"Voice transcript [{tenant_slug}]: {transcript[:100]}")
            return {"status": "ok"}

        else:
            logger.debug(f"Unhandled voice event: {event_type}")
            return {"status": "ok"}

    async def _handle_assistant_request(
        self, tenant_slug: str, payload: dict
    ) -> dict:
        """
        Vapi calls this when a new call starts.
        We return the assistant configuration (system prompt, tools, voice settings).

        This is WHERE WE DEFINE the AI persona for phone calls.
        Same brain as chat, but with voice-specific adjustments:
        - Shorter responses (people don't like long phone monologues)
        - More natural conversational style
        - Clear call-to-action at the end
        """
        tenant = await self._load_tenant(tenant_slug)
        if not tenant:
            return {"error": "Gym not found"}

        settings = tenant.settings or {}
        tenant_config = {
            "gym_name": tenant.name,
            "address": tenant.address or "",
            "city": tenant.city or "",
            "phone": tenant.phone or "",
            "timings": settings.get("timings", "Contact us for timings"),
            "plans": settings.get("plans", []),
            "trainers": settings.get("trainers", []),
        }

        system_prompt = build_system_prompt(tenant_config)

        # Add voice-specific instructions
        voice_addendum = """

━━━ VOICE CALL SPECIFIC RULES ━━━
• You are speaking on a PHONE CALL, not text chat.
• Keep responses SHORT — 1-2 sentences max. People hate long phone monologues.
• Speak naturally with filler words occasionally ("So...", "Great!", "Alright").
• Always ask ONE question at a time and WAIT for the answer.
• If there's silence, give a brief prompt: "Are you there?" or "Anything else?"
• End every response with a clear next step or question.
• Don't use emojis or markdown — this is spoken, not written.
"""
        system_prompt += voice_addendum

        # Build Vapi assistant config
        # Vapi tool format is slightly different from OpenAI format
        vapi_tools = []
        for tool in CHATBOT_TOOLS:
            fn = tool.get("function", {})
            vapi_tools.append({
                "type": "function",
                "function": {
                    "name": fn.get("name"),
                    "description": fn.get("description"),
                    "parameters": fn.get("parameters"),
                },
                "server": {
                    "url": f"https://yourapi.com/api/v1/webhooks/voice/{tenant_slug}",
                },
            })

        # Voice ID — use cloned voice if available, otherwise default
        voice_id = settings.get("voice_clone_id", "alloy")  # Vapi default voices

        return {
            "assistant": {
                "model": {
                    "provider": "groq",  # or "openai"
                    "model": "llama-3.3-70b-versatile",
                    "systemMessage": system_prompt,
                    "tools": vapi_tools,
                },
                "voice": {
                    "provider": "11labs",  # ElevenLabs for high quality
                    "voiceId": voice_id,
                },
                "firstMessage": f"Hello! Thank you for calling {tenant.name}. How can I help you today?",
                "endCallMessage": "Thank you for calling! We look forward to seeing you at the gym. Bye!",
                "silenceTimeoutSeconds": 30,
                "maxDurationSeconds": 600,  # 10 min max call
                "transcriber": {
                    "provider": "deepgram",
                    "language": "en",
                },
            }
        }

    async def _handle_function_call(
        self, tenant_slug: str, payload: dict
    ) -> dict:
        """
        Vapi's AI decided to call a tool (save_lead_info, book_trial, etc.)
        We execute it and return the result so the AI can continue naturally.
        """
        message = payload.get("message", {})
        function_call = message.get("functionCall", {})
        tool_name = function_call.get("name", "")
        arguments = function_call.get("parameters", {})

        logger.info(f"Voice AI function call: {tool_name}({arguments})")

        tenant = await self._load_tenant(tenant_slug)
        if not tenant:
            return {"result": "Sorry, I couldn't process that right now."}

        # Get caller info from the payload
        call = message.get("call", {})
        caller_number = call.get("customer", {}).get("number", "")

        # Process through our chatbot's tool execution
        # We reuse the SAME tool logic from the chatbot
        result = await process_message(
            db=self.db,
            tenant_id=tenant.id,
            channel="voice",
            external_id=caller_number or f"voice_{call.get('id', 'unknown')}",
            message=f"[TOOL CALL: {tool_name}({arguments})]",
            sender_name=arguments.get("name"),
        )

        return {"result": result.get("reply", "Done! What else can I help with?")}

    async def _handle_end_of_call(
        self, tenant_slug: str, payload: dict
    ) -> dict:
        """
        Call has ended. Vapi sends us the full transcript + summary.

        We:
        1. Save the full call record
        2. Extract lead data from the transcript (if not already saved)
        3. Trigger follow-up sequence
        """
        message = payload.get("message", {})
        call = message.get("call", {})
        transcript = message.get("transcript", "")
        summary = message.get("summary", "")
        duration = message.get("durationSeconds", 0)
        ended_reason = message.get("endedReason", "unknown")
        caller_number = call.get("customer", {}).get("number", "")

        logger.info(
            f"Voice call ended [{tenant_slug}]: "
            f"duration={duration}s, reason={ended_reason}, "
            f"caller={caller_number}"
        )

        # Save call summary as a message in the conversation
        tenant = await self._load_tenant(tenant_slug)
        if tenant and caller_number:
            # The conversation was already created during the call
            # Just log the summary
            from app.models.message_log import MessageLog
            log = MessageLog(
                tenant_id=tenant.id,
                recipient_phone=caller_number,
                channel="voice",
                direction="inbound",
                content=f"[VOICE CALL] Duration: {duration}s | Summary: {summary[:500]}",
                delivery_status="delivered",
            )
            self.db.add(log)
            await self.db.flush()

        return {"status": "ok"}

    async def _load_tenant(self, tenant_slug: str) -> Optional[Tenant]:
        """Load tenant by slug."""
        result = await self.db.execute(
            select(Tenant).where(Tenant.slug == tenant_slug, Tenant.is_active == True)
        )
        return result.scalar_one_or_none()

    async def create_vapi_assistant(
        self,
        tenant_id: uuid.UUID,
        vapi_api_key: str,
    ) -> dict:
        """
        Create a Vapi assistant via their API for a specific gym.

        Called during gym onboarding.

        💡 REQUIRES: Vapi API key stored in tenant settings

        Returns:
            {"success": bool, "assistant_id": str}
        """
        tenant_result = await self.db.execute(
            select(Tenant).where(Tenant.id == tenant_id)
        )
        tenant = tenant_result.scalar_one_or_none()
        if not tenant:
            return {"success": False, "error": "Tenant not found"}

        settings = tenant.settings or {}

        payload = {
            "name": f"{tenant.name} AI Receptionist",
            "model": {
                "provider": "groq",
                "model": "llama-3.3-70b-versatile",
                "systemMessage": build_system_prompt({
                    "gym_name": tenant.name,
                    "address": tenant.address or "",
                    "city": tenant.city or "",
                    "phone": tenant.phone or "",
                    "timings": settings.get("timings", ""),
                    "plans": settings.get("plans", []),
                    "trainers": settings.get("trainers", []),
                }),
            },
            "voice": {
                "provider": "11labs",
                "voiceId": settings.get("voice_clone_id", "alloy"),
            },
            "firstMessage": f"Hello! Thank you for calling {tenant.name}. How can I help you today?",
            "serverUrl": f"https://yourapi.com/api/v1/webhooks/voice/{tenant.slug}",
        }

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://api.vapi.ai/assistant",
                    json=payload,
                    headers={
                        "Authorization": f"Bearer {vapi_api_key}",
                        "Content-Type": "application/json",
                    },
                    timeout=15,
                )

            if response.status_code in (200, 201):
                data = response.json()
                assistant_id = data.get("id", "")

                # Save assistant ID in tenant settings
                settings["vapi_assistant_id"] = assistant_id
                tenant.settings = settings
                await self.db.flush()

                logger.info(f"Vapi assistant created for {tenant.name}: {assistant_id}")
                return {"success": True, "assistant_id": assistant_id}
            else:
                logger.error(f"Vapi API error: {response.status_code} — {response.text}")
                return {"success": False, "error": response.text}

        except Exception as e:
            logger.error(f"Vapi assistant creation failed: {e}")
            return {"success": False, "error": str(e)}
