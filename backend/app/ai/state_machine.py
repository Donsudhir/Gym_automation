"""
Conversation State Machine — tracks where each lead is in the conversation flow.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
WHY A STATE MACHINE?
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Even though our LLM is smart, we need to TRACK what stage each
conversation is at. This helps us:

  1. KNOW when a lead is fully collected (for analytics)
  2. TRIGGER automations at the right time (follow-ups after booking)
  3. MEASURE the funnel (how many go from greeting → booking → converted)
  4. PREVENT duplicate actions (don't save lead info twice)
  5. RESUME conversations when a lead comes back after hours/days

The state machine DOESN'T control the conversation flow — the LLM does.
The state machine OBSERVES what's happening and tracks progress.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
STATE FLOW DIAGRAM
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    NEW_CONVERSATION
         │
         ▼
      GREETING ──────────────────┐
         │                       │
         ▼                       │
      ANSWERING ◄───────────┐    │
         │                  │    │
         ▼                  │    │
      COLLECTING ──────────►│    │
         │                       │
         ▼                       │
      QUALIFYING                 │
         │                       │
         ├──► OBJECTION_HANDLING─┘
         │
         ▼
      BOOKING
         │
         ▼
      COMPLETE ──────► (triggers follow-up automation)
         │
         ▼
      HUMAN_TAKEOVER (if requested at any point)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

from enum import Enum
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class ConversationState(str, Enum):
    """
    All possible states a conversation can be in.
    Using str, Enum so it's JSON-serializable (stored in DB as a string).
    """
    GREETING = "GREETING"
    ANSWERING = "ANSWERING"
    COLLECTING = "COLLECTING"
    QUALIFYING = "QUALIFYING"
    BOOKING = "BOOKING"
    OBJECTION_HANDLING = "OBJECTION_HANDLING"
    COMPLETE = "COMPLETE"
    HUMAN_TAKEOVER = "HUMAN_TAKEOVER"
    FOLLOW_UP = "FOLLOW_UP"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Required fields to consider a lead "fully collected"
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

REQUIRED_LEAD_FIELDS = {"name", "phone"}
DESIRED_LEAD_FIELDS = {"name", "phone", "goal", "age"}  # Nice to have


class ConversationTracker:
    """
    Tracks the progress of a conversation and determines state transitions.

    💡 HOW IT WORKS:
       After each AI response + tool call, we call update_state() which
       looks at what happened and what data we have to decide the new state.

       This is an OBSERVER pattern — it watches what the LLM is doing and
       updates its tracking accordingly.

    Usage:
        tracker = ConversationTracker(current_state="GREETING", collected_fields=set())
        new_state = tracker.update_state(
            tool_called="save_lead_info",
            collected_fields={"name", "phone"},
            message_count=5,
        )
    """

    def __init__(
        self,
        current_state: str = ConversationState.GREETING,
        collected_fields: Optional[set] = None,
    ):
        self.current_state = ConversationState(current_state)
        self.collected_fields = collected_fields or set()

    def update_state(
        self,
        tool_called: Optional[str] = None,
        collected_fields: Optional[set] = None,
        message_count: int = 0,
    ) -> ConversationState:
        """
        Determine the next state based on what just happened.

        Args:
            tool_called: Name of the tool the AI called (if any)
            collected_fields: Set of field names we now have for this lead
            message_count: Total messages in this conversation

        Returns:
            New ConversationState

        State Transition Logic:
        ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        """
        if collected_fields:
            self.collected_fields = collected_fields

        old_state = self.current_state

        # ── Tool-based transitions (highest priority) ──

        if tool_called == "transfer_to_human":
            self.current_state = ConversationState.HUMAN_TAKEOVER
            logger.info(f"State: {old_state} → HUMAN_TAKEOVER (transfer requested)")
            return self.current_state

        if tool_called == "book_trial":
            self.current_state = ConversationState.COMPLETE
            logger.info(f"State: {old_state} → COMPLETE (trial booked)")
            return self.current_state

        if tool_called == "save_lead_info":
            # Check how complete the lead data is
            if self.has_required_fields:
                if self.has_desired_fields:
                    self.current_state = ConversationState.QUALIFYING
                else:
                    self.current_state = ConversationState.COLLECTING
            else:
                self.current_state = ConversationState.COLLECTING

            logger.info(
                f"State: {old_state} → {self.current_state} "
                f"(lead saved, fields: {self.collected_fields})"
            )
            return self.current_state

        # ── Message-count based transitions ──

        if self.current_state == ConversationState.GREETING and message_count >= 2:
            # After first exchange, we're either answering or collecting
            if self.collected_fields:
                self.current_state = ConversationState.COLLECTING
            else:
                self.current_state = ConversationState.ANSWERING

        elif self.current_state == ConversationState.ANSWERING:
            # If we start collecting data, move to COLLECTING
            if self.collected_fields:
                self.current_state = ConversationState.COLLECTING

        elif self.current_state == ConversationState.COLLECTING:
            # If we have all desired fields, move to QUALIFYING
            if self.has_desired_fields:
                self.current_state = ConversationState.QUALIFYING

        elif self.current_state == ConversationState.QUALIFYING:
            # Qualifying stays until booking or objection or timeout
            pass

        if old_state != self.current_state:
            logger.info(f"State: {old_state} → {self.current_state}")

        return self.current_state

    @property
    def has_required_fields(self) -> bool:
        """Do we have the minimum required lead fields (name + phone)?"""
        return REQUIRED_LEAD_FIELDS.issubset(self.collected_fields)

    @property
    def has_desired_fields(self) -> bool:
        """Do we have all the nice-to-have fields?"""
        return DESIRED_LEAD_FIELDS.issubset(self.collected_fields)

    @property
    def is_complete(self) -> bool:
        """Has the conversation reached a terminal state?"""
        return self.current_state in {
            ConversationState.COMPLETE,
            ConversationState.HUMAN_TAKEOVER,
        }

    @property
    def completion_percentage(self) -> int:
        """
        How complete is the lead data collection?
        Used for analytics and dashboard progress indicators.
        """
        all_fields = {"name", "phone", "age", "goal", "preferred_time", "weight", "experience"}
        collected = len(self.collected_fields.intersection(all_fields))
        return round(collected / len(all_fields) * 100)

    def to_dict(self) -> dict:
        """Serialize for storage in DB (JSONB)."""
        return {
            "state": self.current_state.value,
            "collected_fields": list(self.collected_fields),
            "completion_percentage": self.completion_percentage,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ConversationTracker":
        """Deserialize from DB storage."""
        return cls(
            current_state=data.get("state", ConversationState.GREETING),
            collected_fields=set(data.get("collected_fields", [])),
        )
