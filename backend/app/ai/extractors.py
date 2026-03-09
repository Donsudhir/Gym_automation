"""
Information Extractors — pull structured data from unstructured messages.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
WHY DO WE NEED THIS?
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

The AI chatbot ALREADY extracts info via function calling (save_lead_info).
But sometimes:
  - The AI forgets to call the tool
  - The message comes from a channel that doesn't go through the AI
  - We need to validate/normalize what the AI extracted (phone numbers!)
  - A walk-in fills a form and we need to parse free-text fields

This module handles:
  1. Phone number normalization (Indian format → +91XXXXXXXXXX)
  2. Name extraction from free text
  3. Goal keyword detection (for quick auto-tagging)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PHONE NUMBER HANDLING
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Indian phone numbers come in many formats:
  - 9876543210
  - 09876543210
  - +919876543210
  - 91 9876543210
  - 98765 43210

We normalize ALL of these to: +919876543210
This is critical because WhatsApp uses this format.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PHONE NUMBER EXTRACTION & NORMALIZATION
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# Regex to find phone numbers in text
# Handles: +91XXXXXXXXXX, 91XXXXXXXXXX, 0XXXXXXXXXX, XXXXXXXXXX (10 digits)
PHONE_PATTERN = re.compile(
    r'(?:\+?91[\s\-]?)?'     # Optional +91 or 91 prefix
    r'(?:0)?'                  # Optional leading 0
    r'([6-9]\d{4}[\s\-]?\d{4,5})',  # Indian mobile: starts with 6-9, 10 digits
    re.VERBOSE,
)


def normalize_phone(phone: str) -> Optional[str]:
    """
    Normalize any Indian phone number format to +91XXXXXXXXXX.

    Examples:
        normalize_phone("9876543210")     → "+919876543210"
        normalize_phone("+91 98765 43210") → "+919876543210"
        normalize_phone("09876543210")    → "+919876543210"
        normalize_phone("91-9876543210")  → "+919876543210"
        normalize_phone("invalid")        → None

    Args:
        phone: Raw phone number string in any format

    Returns:
        Normalized phone string (+91XXXXXXXXXX) or None if invalid
    """
    if not phone:
        return None

    # Remove all spaces, dashes, dots, brackets
    cleaned = re.sub(r'[\s\-\.\(\)\+]', '', str(phone))

    # Remove leading 91 or 0
    if cleaned.startswith('91') and len(cleaned) == 12:
        cleaned = cleaned[2:]
    elif cleaned.startswith('0') and len(cleaned) == 11:
        cleaned = cleaned[1:]

    # Validate: must be 10 digits starting with 6-9
    if re.match(r'^[6-9]\d{9}$', cleaned):
        return f"+91{cleaned}"

    logger.debug(f"Could not normalize phone: {phone}")
    return None


def extract_phone_from_text(text: str) -> Optional[str]:
    """
    Find and extract a phone number from free text.

    Examples:
        "My number is 9876543210"  → "+919876543210"
        "Call me at 98765-43210"   → "+919876543210"
        "No phone here"           → None

    Args:
        text: Free-form text that might contain a phone number

    Returns:
        Normalized phone number or None
    """
    match = PHONE_PATTERN.search(text)
    if match:
        return normalize_phone(match.group(0))
    return None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# GOAL DETECTION — Quick auto-tagging from keywords
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# Keyword → goal mapping (supports Hindi + English + common slang)
GOAL_KEYWORDS = {
    "weight loss": [
        "weight loss", "lose weight", "fat loss", "slim", "wajan kam",
        "pet kam", "belly fat", "motapa", "patla", "fat reduce",
        "reduce weight", "diet", "calorie"
    ],
    "muscle gain": [
        "muscle", "bulk", "mass", "build body", "bodybuilding",
        "body banani", "gym body", "bicep", "chest", "six pack",
        "abs", "muscular", "strength gain", "dole"
    ],
    "general fitness": [
        "fit", "fitness", "healthy", "health", "stamina", "energy",
        "active", "exercise", "workout", "general", "overall"
    ],
    "sports training": [
        "sport", "cricket", "football", "running", "marathon",
        "athletic", "performance", "speed", "agility"
    ],
    "rehab": [
        "injury", "rehab", "rehabilitation", "pain", "recovery",
        "doctor", "physio", "back pain", "knee"
    ],
}


def detect_goal(text: str) -> Optional[str]:
    """
    Auto-detect fitness goal from message text.

    Examples:
        detect_goal("I want to lose weight")     → "weight loss"
        detect_goal("body banani hai")            → "muscle gain"
        detect_goal("just general fitness chahiye") → "general fitness"
        detect_goal("hi there")                   → None

    Args:
        text: User message text

    Returns:
        Detected goal string or None
    """
    text_lower = text.lower()

    for goal, keywords in GOAL_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            return goal

    return None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DATA NORMALIZATION — Clean up AI-extracted data before saving
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def normalize_lead_data(raw_data: dict) -> dict:
    """
    Clean and normalize lead data extracted by the AI.

    This is called BEFORE saving to the database. It:
      - Normalizes phone numbers
      - Trims whitespace from strings
      - Validates age/weight are reasonable
      - Standardizes goal text

    Args:
        raw_data: Dict of fields from AI's save_lead_info tool call

    Returns:
        Cleaned dict ready for database insertion

    Example:
        raw = {"name": "  Rahul  ", "phone": "98765 43210", "age": 25}
        clean = normalize_lead_data(raw)
        # → {"name": "Rahul", "phone": "+919876543210", "age": 25}
    """
    cleaned = {}

    # Name: strip whitespace, title case
    if raw_data.get("name"):
        cleaned["name"] = str(raw_data["name"]).strip().title()

    # Phone: normalize to +91XXXXXXXXXX
    if raw_data.get("phone"):
        normalized = normalize_phone(str(raw_data["phone"]))
        if normalized:
            cleaned["phone"] = normalized
        else:
            cleaned["phone"] = str(raw_data["phone"]).strip()

    # Email: lowercase, strip
    if raw_data.get("email"):
        cleaned["email"] = str(raw_data["email"]).strip().lower()

    # Age: validate range 10-100
    if raw_data.get("age"):
        try:
            age = int(raw_data["age"])
            if 10 <= age <= 100:
                cleaned["age"] = age
        except (ValueError, TypeError):
            pass

    # Goal: standardize
    if raw_data.get("goal"):
        goal = str(raw_data["goal"]).strip().lower()
        # Try to map to our standard goals
        detected = detect_goal(goal)
        cleaned["goal"] = detected or goal

    # Weight: validate range 20-300 kg
    if raw_data.get("weight"):
        try:
            weight = float(raw_data["weight"])
            if 20 <= weight <= 300:
                cleaned["weight"] = weight
        except (ValueError, TypeError):
            pass

    # Height: validate range 100-250 cm
    if raw_data.get("height"):
        try:
            height = float(raw_data["height"])
            if 100 <= height <= 250:
                cleaned["height"] = height
        except (ValueError, TypeError):
            pass

    # Preferred time: normalize
    if raw_data.get("preferred_time"):
        cleaned["preferred_time"] = str(raw_data["preferred_time"]).strip().lower()

    # Experience: normalize to standard values
    if raw_data.get("experience"):
        exp = str(raw_data["experience"]).strip().lower()
        if any(w in exp for w in ["begin", "new", "first", "never", "start", "naya"]):
            cleaned["experience"] = "beginner"
        elif any(w in exp for w in ["intermediate", "some", "few months", "thoda"]):
            cleaned["experience"] = "intermediate"
        elif any(w in exp for w in ["advance", "expert", "years", "experience"]):
            cleaned["experience"] = "advanced"
        else:
            cleaned["experience"] = exp

    return cleaned
