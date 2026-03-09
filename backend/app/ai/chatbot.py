"""
Main Chatbot Class — the central brain that orchestrates everything.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ARCHITECTURE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

This is the SINGLE ENTRY POINT for all chat interactions, regardless
of channel (WhatsApp, Instagram, Web, Voice). Every message goes through:

    User Message
         │
         ▼
    ┌─────────────┐     ┌──────────────┐
    │  Load/Create │────►│  Build System │
    │  Conversation│     │  Prompt       │
    └──────┬──────┘     └──────┬───────┘
           │                    │
           ▼                    ▼
    ┌──────────────────────────────────┐
    │  Call LLM (with conversation     │
    │  history + tools)                │
    └──────────────┬───────────────────┘
                   │
          ┌────────┴────────┐
          ▼                 ▼
    ┌──────────┐     ┌──────────────┐
    │ Text     │     │ Tool Call    │
    │ Response │     │ (save_lead,  │
    └────┬─────┘     │  book_trial) │
         │           └──────┬───────┘
         │                  │
         │           ┌──────▼──────┐
         │           │ Execute     │
         │           │ Tool Action │
         │           └──────┬──────┘
         │                  │
         ▼                  ▼
    ┌──────────────────────────────────┐
    │  Save messages to DB             │
    │  Update conversation state       │
    │  Emit events if needed           │
    └──────────────────────────────────┘
                   │
                   ▼
           Return AI Response

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
KEY DESIGN DECISIONS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. STATELESS per call: Each handle_message() call loads context from DB,
   processes, and saves back. No in-memory state between calls.
   This means any server instance can handle any conversation.

2. TOOL EXECUTION: When the AI calls save_lead_info or book_trial, we
   execute it immediately, get the result, and feed it back to the AI
   so it can craft a natural response.

3. CONVERSATION HISTORY: We send the last N messages to the LLM for
   context. This keeps token usage manageable while preserving context.

4. TENANT ISOLATION: Each chatbot call requires a tenant_id. The system
   prompt, plans, and trainers are ALL tenant-specific.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import json
import uuid
import logging
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm_client import llm_client
from app.ai.prompts import build_system_prompt, CHATBOT_TOOLS
from app.ai.state_machine import ConversationTracker
from app.ai.extractors import normalize_lead_data, extract_phone_from_text, detect_goal
from app.core.events import Events, emit_event
from app.models.conversation import Conversation
from app.models.lead import Lead
from app.models.tenant import Tenant
from app.models.booking import Booking

logger = logging.getLogger(__name__)

# Maximum messages to include in LLM context (to control token costs)
MAX_HISTORY_MESSAGES = 20


class GymChatbot:
    """
    The main chatbot orchestrator.

    💡 USAGE:
        chatbot = GymChatbot(db_session)
        response = await chatbot.handle_message(
            tenant_id=tenant.id,
            channel="whatsapp",
            external_id="+919876543210",  # sender's phone/ID
            message="Hi, what are your timings?",
        )
        print(response["reply"])  # AI's response text
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def handle_message(
        self,
        tenant_id: uuid.UUID,
        channel: str,
        external_id: str,
        message: str,
        sender_name: Optional[str] = None,
    ) -> dict[str, Any]:
        """
        Process an incoming message and return the AI's response.

        This is the MAIN METHOD — called by all channel handlers
        (WhatsApp webhook, Instagram webhook, web chat endpoint).

        Args:
            tenant_id: Which gym this message belongs to
            channel: Where the message came from: "whatsapp" | "instagram" | "webchat" | "voice"
            external_id: Sender identifier (phone number for WhatsApp, user ID for Instagram)
            message: The actual message text
            sender_name: Optional name if known from the channel

        Returns:
            dict with keys:
              - reply: str — the AI's text response to send back
              - conversation_id: UUID — for tracking
              - lead_id: UUID | None — if a lead was created/updated
              - state: str — current conversation state
              - actions_taken: list — what tool calls were executed

        ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        STEP-BY-STEP FLOW:
        ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        1. Load tenant config (gym details for the prompt)
        2. Find or create conversation in DB
        3. Find or create lead in DB
        4. Build system prompt with gym data
        5. Call LLM with history + tools
        6. If tool called → execute it → feed result back to LLM
        7. Save all messages to conversation
        8. Update conversation state
        9. Return the AI's final response
        """
        actions_taken = []

        # ── Step 1: Load tenant (gym) config ──
        tenant = await self._load_tenant(tenant_id)
        if not tenant:
            return {"reply": "Sorry, something went wrong. Please try again later.", "error": "Tenant not found"}

        tenant_config = self._build_tenant_config(tenant)

        # ── Step 2: Find or create conversation ──
        conversation = await self._get_or_create_conversation(
            tenant_id=tenant_id,
            channel=channel,
            external_id=external_id,
        )

        # ── Step 3: Find or create lead ──
        lead = await self._get_or_create_lead(
            tenant_id=tenant_id,
            conversation=conversation,
            channel=channel,
            external_id=external_id,
            sender_name=sender_name,
        )

        # ── Step 4: Add user message to conversation history ──
        now = datetime.now(timezone.utc).isoformat()
        conversation.messages = conversation.messages + [
            {"role": "user", "content": message, "timestamp": now}
        ]

        # ── Step 5: Build system prompt ──
        system_prompt = build_system_prompt(tenant_config)

        # ── Step 6: Prepare message history for LLM (trim to last N) ──
        llm_messages = self._prepare_llm_messages(conversation.messages)

        # ── Step 7: Call LLM with tools ──
        try:
            llm_response = await llm_client.chat_with_tools(
                system_prompt=system_prompt,
                messages=llm_messages,
                tools=CHATBOT_TOOLS,
            )
        except Exception as e:
            logger.error(f"LLM call failed: {e}")
            return {
                "reply": "I'm having a moment! 😅 Could you try again in a few seconds?",
                "conversation_id": str(conversation.id),
                "lead_id": str(lead.id) if lead else None,
                "state": conversation.state,
                "actions_taken": [],
                "error": str(e),
            }

        # ── Step 8: Handle tool calls (if any) ──
        final_reply = llm_response["content"]

        if llm_response["type"] == "tool_call":
            tool_results = []

            for tool_call in llm_response["tool_calls"]:
                result = await self._execute_tool(
                    tool_name=tool_call["name"],
                    arguments=tool_call["arguments"],
                    tenant=tenant,
                    lead=lead,
                    conversation=conversation,
                )
                tool_results.append(result)
                actions_taken.append({
                    "tool": tool_call["name"],
                    "args": tool_call["arguments"],
                    "result": result["message"],
                })

            # Feed tool results back to LLM for a natural response
            tool_response_messages = llm_messages.copy()

            # Add the assistant's tool call message
            tool_response_messages.append({
                "role": "assistant",
                "content": llm_response["content"] or None,
                "tool_calls": [
                    {
                        "id": tc["id"],
                        "type": "function",
                        "function": {
                            "name": tc["name"],
                            "arguments": json.dumps(tc["arguments"]),
                        },
                    }
                    for tc in llm_response["tool_calls"]
                ],
            })

            # Add tool results
            for tc, result in zip(llm_response["tool_calls"], tool_results):
                tool_response_messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": json.dumps(result),
                })

            # Get final natural response from LLM
            try:
                followup = await llm_client.chat(
                    system_prompt=system_prompt,
                    messages=tool_response_messages,
                )
                final_reply = followup
            except Exception as e:
                logger.error(f"LLM follow-up call failed: {e}")
                # Use tool result message as fallback
                final_reply = tool_results[0].get("user_message", "Done! How else can I help?")

        # ── Step 9: Save AI response to conversation ──
        conversation.messages = conversation.messages + [
            {"role": "assistant", "content": final_reply, "timestamp": datetime.now(timezone.utc).isoformat()}
        ]

        # ── Step 10: Update conversation state ──
        tracker = ConversationTracker(
            current_state=conversation.state,
            collected_fields=set(lead.data.keys()) if lead and lead.data else set(),
        )
        for action in actions_taken:
            tracker.update_state(
                tool_called=action["tool"],
                collected_fields=set(lead.data.keys()) if lead and lead.data else set(),
                message_count=len(conversation.messages),
            )
        if not actions_taken:
            tracker.update_state(
                message_count=len(conversation.messages),
                collected_fields=set(lead.data.keys()) if lead and lead.data else set(),
            )

        conversation.state = tracker.current_state.value

        # Persist everything
        await self.db.flush()

        logger.info(
            f"[{channel}] {external_id} → State: {conversation.state} | "
            f"Tools: {[a['tool'] for a in actions_taken]} | "
            f"Lead fields: {list(lead.data.keys()) if lead and lead.data else []}"
        )

        return {
            "reply": final_reply,
            "conversation_id": str(conversation.id),
            "lead_id": str(lead.id) if lead else None,
            "state": conversation.state,
            "actions_taken": actions_taken,
        }

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # PRIVATE HELPER METHODS
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def _load_tenant(self, tenant_id: uuid.UUID) -> Optional[Tenant]:
        """Load tenant from DB."""
        result = await self.db.execute(
            select(Tenant).where(Tenant.id == tenant_id, Tenant.is_active == True)
        )
        return result.scalar_one_or_none()

    def _build_tenant_config(self, tenant: Tenant) -> dict:
        """
        Transform a Tenant model into the config dict expected by build_system_prompt().
        Merges the DB fields with the JSONB settings.
        """
        settings = tenant.settings or {}
        return {
            "gym_name": tenant.name,
            "address": tenant.address or "",
            "city": tenant.city or "",
            "phone": tenant.phone or "",
            "timings": settings.get("timings", "Contact us for timings"),
            "plans": settings.get("plans", []),
            "trainers": settings.get("trainers", []),
            "custom_prompt": settings.get("chatbot_prompt_override"),
        }

    async def _get_or_create_conversation(
        self,
        tenant_id: uuid.UUID,
        channel: str,
        external_id: str,
    ) -> Conversation:
        """
        Find an existing active conversation for this user, or create a new one.

        We look up by (tenant_id, channel, external_id) — e.g., a specific
        WhatsApp number talking to a specific gym.

        💡 WHY NOT ALWAYS CREATE NEW?
           Because a user might send multiple messages over hours/days.
           We want to maintain context so the AI remembers what was discussed.
        """
        result = await self.db.execute(
            select(Conversation).where(
                Conversation.tenant_id == tenant_id,
                Conversation.channel == channel,
                Conversation.external_id == external_id,
                Conversation.is_human_takeover == False,
            ).order_by(Conversation.created_at.desc())
        )
        conversation = result.scalar_one_or_none()

        if conversation:
            return conversation

        # Create new conversation
        conversation = Conversation(
            tenant_id=tenant_id,
            channel=channel,
            external_id=external_id,
            state="GREETING",
            messages=[],
        )
        self.db.add(conversation)
        await self.db.flush()

        logger.info(f"New conversation created: {channel}/{external_id}")
        return conversation

    async def _get_or_create_lead(
        self,
        tenant_id: uuid.UUID,
        conversation: Conversation,
        channel: str,
        external_id: str,
        sender_name: Optional[str] = None,
    ) -> Optional[Lead]:
        """
        Find an existing lead for this contact, or create a new one.

        For WhatsApp: external_id is the phone number → search by phone.
        For Instagram: external_id is the IG user ID → search by data.instagram_id.
        For Web: external_id might be a session ID → create a fresh lead.
        """
        lead = None

        # Try to find existing lead by phone (WhatsApp) or conversation link
        if channel == "whatsapp" and external_id:
            from app.ai.extractors import normalize_phone
            phone = normalize_phone(external_id)
            if phone:
                result = await self.db.execute(
                    select(Lead).where(
                        Lead.tenant_id == tenant_id,
                        Lead.phone == phone,
                    )
                )
                lead = result.scalar_one_or_none()

        # Try by conversation link
        if not lead and conversation.lead_id:
            result = await self.db.execute(
                select(Lead).where(Lead.id == conversation.lead_id)
            )
            lead = result.scalar_one_or_none()

        # Create new lead if not found
        if not lead:
            phone = normalize_lead_data({"phone": external_id}).get("phone") if channel == "whatsapp" else None

            lead = Lead(
                tenant_id=tenant_id,
                name=sender_name,
                phone=phone,
                source=channel,
                status="new",
                data={},
            )
            self.db.add(lead)
            await self.db.flush()

            # Emit lead created event
            await emit_event(Events.LEAD_CREATED, {
                "lead_id": str(lead.id),
                "tenant_id": str(tenant_id),
                "source": channel,
            })

            logger.info(f"New lead created: {lead.id} via {channel}")

        # Link conversation to lead
        if not conversation.lead_id:
            conversation.lead_id = lead.id

        return lead

    def _prepare_llm_messages(self, messages: list[dict]) -> list[dict[str, str]]:
        """
        Prepare conversation history for the LLM call.

        - Trim to last MAX_HISTORY_MESSAGES
        - Only include role + content (strip timestamps, metadata)
        - Filter out tool messages (they're internal)
        """
        # Filter to user/assistant messages only
        chat_messages = [
            {"role": m["role"], "content": m["content"]}
            for m in messages
            if m.get("role") in ("user", "assistant") and m.get("content")
        ]

        # Keep last N messages for context
        return chat_messages[-MAX_HISTORY_MESSAGES:]

    async def _execute_tool(
        self,
        tool_name: str,
        arguments: dict,
        tenant: Tenant,
        lead: Optional[Lead],
        conversation: Conversation,
    ) -> dict:
        """
        Execute a tool called by the AI and return the result.

        Each tool maps to a real action in our system:
          - save_lead_info → update lead record in DB
          - book_trial     → create booking in DB + (later) Google Calendar
          - transfer_to_human → flag conversation for human takeover
          - send_plan_info → return plan details for the AI to share

        Returns:
            dict with: success (bool), message (str), data (dict)
        """
        logger.info(f"Executing tool: {tool_name} with args: {arguments}")

        if tool_name == "save_lead_info":
            return await self._tool_save_lead_info(arguments, lead)

        elif tool_name == "book_trial":
            return await self._tool_book_trial(arguments, tenant, lead)

        elif tool_name == "transfer_to_human":
            return await self._tool_transfer_to_human(arguments, conversation)

        elif tool_name == "send_plan_info":
            return await self._tool_send_plan_info(arguments, tenant)

        else:
            logger.warning(f"Unknown tool called: {tool_name}")
            return {"success": False, "message": f"Unknown tool: {tool_name}"}

    async def _tool_save_lead_info(self, arguments: dict, lead: Optional[Lead]) -> dict:
        """
        Save/update lead information extracted by the AI.

        💡 MERGE STRATEGY: We don't overwrite — we MERGE new fields into
           existing data. So if the AI calls this multiple times as it
           learns more, nothing is lost.
        """
        if not lead:
            return {"success": False, "message": "No lead to update"}

        # Normalize the data
        cleaned = normalize_lead_data(arguments)

        # Update top-level lead fields
        if cleaned.get("name") and not lead.name:
            lead.name = cleaned["name"]
        elif cleaned.get("name"):
            lead.name = cleaned["name"]

        if cleaned.get("phone"):
            lead.phone = cleaned["phone"]

        if cleaned.get("email"):
            lead.email = cleaned["email"]

        # Merge into the JSONB data field
        lead_data = lead.data or {}
        for key, value in cleaned.items():
            if key not in ("name", "phone", "email"):  # These are top-level columns
                lead_data[key] = value

        # Also store name/phone in data for the state machine tracking
        if cleaned.get("name"):
            lead_data["name"] = cleaned["name"]
        if cleaned.get("phone"):
            lead_data["phone"] = cleaned["phone"]

        lead.data = lead_data

        # Update status if we have enough data
        if lead.name and lead.phone:
            if lead.status == "new":
                lead.status = "contacted"

        await self.db.flush()

        fields_saved = list(cleaned.keys())
        logger.info(f"Lead {lead.id} updated with fields: {fields_saved}")

        return {
            "success": True,
            "message": f"Saved info: {', '.join(fields_saved)}",
            "user_message": f"Got it! I've noted down {'your' if len(fields_saved) == 1 else 'all your'} details.",
            "data": {"fields_saved": fields_saved},
        }

    async def _tool_book_trial(
        self, arguments: dict, tenant: Tenant, lead: Optional[Lead]
    ) -> dict:
        """
        Book a trial session for the lead.

        For now: creates a booking record in DB.
        Later (Phase 2B): will also create Google Calendar event + send confirmation.
        """
        if not lead:
            return {"success": False, "message": "No lead information available for booking."}

        if not lead.phone and not lead.name:
            return {
                "success": False,
                "message": "Need at least the person's name and phone before booking.",
                "user_message": "I'd love to book that for you! Could you share your name and phone number first?",
            }

        # Create booking
        booking = Booking(
            tenant_id=tenant.id,
            lead_id=lead.id,
            booking_type="trial",
            scheduled_at=datetime.now(timezone.utc),  # Placeholder — will be parsed properly in Phase 2B
            duration_minutes=60,
            status="pending",
            notes=f"Preferred: {arguments.get('preferred_date', 'TBD')} at {arguments.get('preferred_time', 'TBD')}. {arguments.get('notes', '')}",
        )
        self.db.add(booking)

        # Update lead status
        if lead.status in ("new", "contacted"):
            lead.status = "trial_booked"

        await self.db.flush()

        # Emit booking event (for reminders, notifications, etc.)
        await emit_event(Events.BOOKING_CREATED, {
            "booking_id": str(booking.id),
            "tenant_id": str(tenant.id),
            "lead_id": str(lead.id),
        })

        logger.info(f"Trial booked: {booking.id} for lead {lead.id}")

        return {
            "success": True,
            "message": f"Trial booked for {arguments.get('preferred_date')} at {arguments.get('preferred_time')}",
            "user_message": "Your free trial session has been booked! 🎉 Our team will confirm the exact timing shortly.",
            "data": {"booking_id": str(booking.id)},
        }

    async def _tool_transfer_to_human(
        self, arguments: dict, conversation: Conversation
    ) -> dict:
        """Flag conversation for human takeover."""
        conversation.is_human_takeover = True
        await self.db.flush()

        reason = arguments.get("reason", "User requested human agent")
        logger.info(f"Conversation {conversation.id} transferred to human: {reason}")

        return {
            "success": True,
            "message": f"Transferred to human. Reason: {reason}",
            "user_message": "Let me connect you with our team! Someone will reply shortly. 🙏",
        }

    async def _tool_send_plan_info(self, arguments: dict, tenant: Tenant) -> dict:
        """Return plan details so the AI can share them naturally."""
        plan_name = arguments.get("plan_name", "").lower()
        settings = tenant.settings or {}
        plans = settings.get("plans", [])

        # Find matching plan
        for plan in plans:
            if plan_name in plan.get("name", "").lower():
                return {
                    "success": True,
                    "message": f"Plan found: {plan['name']}",
                    "data": plan,
                }

        # No exact match — return all plans
        return {
            "success": True,
            "message": "Here are all available plans",
            "data": {"plans": plans},
        }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# CONVENIENCE FUNCTION — used by channel handlers
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

async def process_message(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    channel: str,
    external_id: str,
    message: str,
    sender_name: Optional[str] = None,
) -> dict:
    """
    Convenience wrapper — creates a GymChatbot instance and processes a message.

    This is what channel handlers (WhatsApp, Instagram, etc.) call.

    Usage:
        result = await process_message(
            db=session,
            tenant_id=tenant.id,
            channel="whatsapp",
            external_id="+919876543210",
            message="Hi!",
        )
        # Send result["reply"] back to the user via WhatsApp
    """
    chatbot = GymChatbot(db)
    return await chatbot.handle_message(
        tenant_id=tenant_id,
        channel=channel,
        external_id=external_id,
        message=message,
        sender_name=sender_name,
    )
