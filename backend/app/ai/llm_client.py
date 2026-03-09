"""
LLM Client — unified wrapper for OpenAI / Claude API calls.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ARCHITECTURE OVERVIEW
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

This module is the SINGLE POINT OF CONTACT with the LLM provider (OpenAI).
Every AI call in the entire system goes through here. This gives us:

  1. Centralized error handling & retry logic
  2. Easy provider switching (OpenAI → Claude → local model)
  3. Token usage tracking for billing per tenant
  4. Consistent logging of all AI interactions

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
HOW FUNCTION CALLING WORKS (Key Concept!)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Instead of writing complex if/else logic to detect what the user wants,
we tell the AI about "tools" (functions) it can call. The AI decides
WHEN to call them based on the conversation.

Example flow:
  User: "I want to join the gym"
  AI thinks: I should collect their info first
  AI says: "Great! What's your name?"
  User: "Rahul, age 25, want to lose weight"
  AI thinks: I have enough info → call save_lead_info()
  AI calls: save_lead_info(name="Rahul", age=25, goal="weight loss")
  Our code: saves to DB, returns confirmation
  AI says: "Thanks Rahul! Let me book you a free trial. When works for you?"

This is MUCH smarter than regex-based chatbots because:
  - The AI understands context and intent naturally
  - No hardcoded conversation trees
  - It handles unexpected inputs gracefully
  - It knows when it has enough data to act

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
USAGE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    from app.ai.llm_client import llm_client

    # Simple text completion
    response = await llm_client.chat(
        system_prompt="You are a helpful gym receptionist.",
        messages=[{"role": "user", "content": "What are your timings?"}],
    )

    # With function calling (tools)
    response = await llm_client.chat_with_tools(
        system_prompt="...",
        messages=[...],
        tools=[save_lead_tool, book_trial_tool],
    )
"""

import json
import logging
from typing import Any, Optional

from openai import AsyncOpenAI, APIError, RateLimitError, APIConnectionError

from app.core.config import settings

logger = logging.getLogger(__name__)


class LLMClient:
    """
    Async wrapper around OpenAI's API with retry logic and function calling.

    💡 WHY A CLASS AND NOT JUST FUNCTIONS?
       - Holds the API client instance (reuses connections)
       - Can track total token usage across calls
       - Easy to mock in tests (swap the whole client)
       - Can switch to Claude/local model by changing just this class
    """

    def __init__(self):
        # Support OpenAI, Groq, or any OpenAI-compatible API
        client_kwargs = {"api_key": settings.OPENAI_API_KEY}
        if settings.OPENAI_BASE_URL:
            client_kwargs["base_url"] = settings.OPENAI_BASE_URL
        self.client = AsyncOpenAI(**client_kwargs)
        self.model = settings.OPENAI_MODEL
        self.total_tokens_used = 0

    async def chat(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
    ) -> str:
        """
        Simple chat completion — send messages, get text response.

        Args:
            system_prompt: The system instruction (persona, rules, gym info)
            messages: Conversation history [{role: "user"/"assistant", content: "..."}]
            model: Override the default model for this call
            temperature: Creativity (0=deterministic, 1=creative). 0.7 is good for chat.
            max_tokens: Maximum response length

        Returns:
            The AI's text response as a string

        Raises:
            Exception: If API call fails after retries
        """
        full_messages = [{"role": "system", "content": system_prompt}] + messages

        try:
            response = await self.client.chat.completions.create(
                model=model or self.model,
                messages=full_messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )

            # Track token usage for billing
            usage = response.usage
            if usage:
                self.total_tokens_used += usage.total_tokens
                logger.debug(
                    f"LLM call: {usage.prompt_tokens} prompt + "
                    f"{usage.completion_tokens} completion = {usage.total_tokens} tokens"
                )

            return response.choices[0].message.content or ""

        except RateLimitError:
            logger.warning("OpenAI rate limit hit — retrying in 5s")
            import asyncio
            await asyncio.sleep(5)
            return await self.chat(system_prompt, messages, model, temperature, max_tokens)

        except APIConnectionError as e:
            logger.error(f"OpenAI connection error: {e}")
            raise

        except APIError as e:
            logger.error(f"OpenAI API error: {e}")
            raise

    async def chat_with_tools(
        self,
        system_prompt: str,
        messages: list[dict],
        tools: list[dict],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1500,
    ) -> dict[str, Any]:
        """
        Chat completion WITH function calling (tools).

        The AI can decide to call one of the provided tools based on the
        conversation context. This is how the chatbot decides when to:
          - Save lead information
          - Book a trial session
          - Generate a diet plan
          - Transfer to a human

        Args:
            system_prompt: System instruction including gym details
            messages: Full conversation history
            tools: List of tool definitions (see TOOL_DEFINITIONS below)
            model: Override model for this call
            temperature: Creativity level
            max_tokens: Max response length

        Returns:
            dict with keys:
              - "type": "text" | "tool_call"
              - "content": str (the AI's text response)
              - "tool_calls": list of {name, arguments} if type is "tool_call"

        ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        TOOL DEFINITION FORMAT (OpenAI function calling schema):
        ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

        {
            "type": "function",
            "function": {
                "name": "save_lead_info",
                "description": "Save collected lead info to the CRM",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "Lead's full name"},
                        "phone": {"type": "string", "description": "Phone number"},
                        "goal": {"type": "string", "description": "Fitness goal"},
                    },
                    "required": ["name"]
                }
            }
        }
        """
        full_messages = [{"role": "system", "content": system_prompt}] + messages

        try:
            response = await self.client.chat.completions.create(
                model=model or self.model,
                messages=full_messages,
                tools=tools,
                tool_choice="auto",  # Let the AI decide when to call tools
                temperature=temperature,
                max_tokens=max_tokens,
            )

            # Track tokens
            usage = response.usage
            if usage:
                self.total_tokens_used += usage.total_tokens
                logger.debug(f"LLM tool call: {usage.total_tokens} tokens used")

            message = response.choices[0].message

            # Case 1: AI wants to call a tool (function)
            if message.tool_calls:
                tool_calls = []
                for tc in message.tool_calls:
                    try:
                        arguments = json.loads(tc.function.arguments)
                    except json.JSONDecodeError:
                        arguments = {}

                    tool_calls.append({
                        "id": tc.id,
                        "name": tc.function.name,
                        "arguments": arguments,
                    })

                logger.info(
                    f"AI decided to call tools: "
                    f"{[tc['name'] for tc in tool_calls]}"
                )

                return {
                    "type": "tool_call",
                    "content": message.content or "",
                    "tool_calls": tool_calls,
                }

            # Case 2: AI just wants to respond with text
            return {
                "type": "text",
                "content": message.content or "",
                "tool_calls": [],
            }

        except RateLimitError:
            logger.warning("OpenAI rate limit hit — retrying")
            import asyncio
            await asyncio.sleep(5)
            return await self.chat_with_tools(
                system_prompt, messages, tools, model, temperature, max_tokens
            )

        except (APIConnectionError, APIError) as e:
            logger.error(f"OpenAI error in tool call: {e}")
            raise

    async def generate_structured(
        self,
        system_prompt: str,
        user_message: str,
        model: Optional[str] = None,
        temperature: float = 0.3,
    ) -> str:
        """
        Generate structured content (diet plans, workout plans, etc.)
        Uses lower temperature for more consistent output.
        """
        return await self.chat(
            system_prompt=system_prompt,
            messages=[{"role": "user", "content": user_message}],
            model=model,
            temperature=temperature,
            max_tokens=2000,
        )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Singleton instance — import this everywhere
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
llm_client = LLMClient()
