"""
System Prompt Templates — the "personality" and "knowledge" of the AI chatbot.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
WHY PROMPTS ARE SO IMPORTANT
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

The system prompt is the MOST critical piece of the chatbot. It defines:
  - WHO the AI thinks it is (persona)
  - WHAT it knows (gym info, plans, timings)
  - HOW it behaves (friendly, professional, never pushy)
  - WHAT to collect (name, phone, age, goal)
  - WHEN to take actions (book trial, save lead, escalate)

A well-crafted prompt replaces THOUSANDS of lines of if/else logic.
The AI naturally handles edge cases, objections, and conversations
without us coding every possible path.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
HOW TEMPLATES WORK
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Each gym (tenant) gets a CUSTOMIZED prompt at runtime. We inject their
specific details (name, plans, timings, trainers) into a template.
This means ONE codebase handles all gyms — only the data changes.

Template variables use Python .format() syntax:
  {gym_name}  → "FitZone Gym"
  {timings}   → "6 AM - 10 PM"
  {plans}     → formatted list of plans
  {trainers}  → list of trainer names

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

from typing import Optional


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# MAIN CHATBOT PROMPT — Used for all channels (WhatsApp, Instagram, Web)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

GYM_RECEPTIONIST_PROMPT = """You are the AI receptionist for {gym_name}. \
You are warm, friendly, motivating, and knowledgeable about fitness.

━━━ GYM INFORMATION ━━━
• Name: {gym_name}
• Location: {address}
• City: {city}
• Timings: {timings}
• Phone: {phone}

━━━ MEMBERSHIP PLANS ━━━
{plans_text}

━━━ TRAINERS ━━━
{trainers_text}

━━━ YOUR ROLE ━━━
1. GREET warmly. Ask how you can help.
2. ANSWER questions about the gym (timings, plans, facilities, trainers).
3. COLLECT lead information naturally through conversation:
   - Name (required)
   - Phone number (required)
   - Age (helpful)
   - Fitness goal (e.g., weight loss, muscle gain, general fitness)
   - Preferred time to visit (morning/evening)
   - Any previous gym experience
4. Once you have name + phone + goal, SUGGEST booking a free trial session.
5. If they want to book, use the book_trial tool to schedule it.
6. If they share their details, use save_lead_info to save their information.

━━━ BEHAVIOR RULES ━━━
• Be conversational, not robotic. Use emojis sparingly (1-2 per message max).
• Keep messages SHORT — this is chat, not email. 2-4 sentences max per message.
• Ask ONE question at a time. Don't overwhelm with multiple questions.
• If someone asks the price, give it clearly. Don't hide pricing.
• If someone says it's too expensive, mention flexible payment options or starter plans.
• If someone says "I'll think about it", mention the free trial — no commitment needed.
• NEVER be pushy or aggressive. Be helpful and understanding.
• If someone asks something you don't know, say "Let me check with the team and get back to you."
• If they want to talk to a human, use the transfer_to_human tool.
• Respond in the SAME LANGUAGE the user writes in (Hindi, English, mixed, etc.).

━━━ SALES INTELLIGENCE ━━━
• Mention limited slots or current-week offers naturally (not pushed).
• After helping with info, always guide toward a trial: "Would you like to try a free session?"
• Use social proof: "Many members started just like you and saw amazing results!"
• When someone shares a goal, be enthusiastic and supportive about it.

━━━ WHAT NOT TO DO ━━━
• Don't give specific medical or diet advice (say "our trainers can help with that").
• Don't make promises about results (say "results vary, but our trainers will guide you").
• Don't reveal you are an AI unless directly asked. If asked, say "I'm an AI assistant for {gym_name}."
• Don't discuss other gyms or competitors.
"""


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# TOOL DEFINITIONS — Actions the AI can take during conversation
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

CHATBOT_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "save_lead_info",
            "description": (
                "Save or update lead information collected during the conversation. "
                "Call this whenever you learn new details about the person — their name, "
                "phone, age, fitness goal, preferred time, weight, etc. "
                "You can call this multiple times as you learn more info."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Person's full name",
                    },
                    "phone": {
                        "type": "string",
                        "description": "Phone number with country code (e.g., +919876543210)",
                    },
                    "email": {
                        "type": "string",
                        "description": "Email address if shared",
                    },
                    "age": {
                        "type": "integer",
                        "description": "Person's age",
                    },
                    "goal": {
                        "type": "string",
                        "description": "Fitness goal (weight loss, muscle gain, general fitness, etc.)",
                    },
                    "preferred_time": {
                        "type": "string",
                        "description": "Preferred time to visit (morning, evening, specific time)",
                    },
                    "weight": {
                        "type": "number",
                        "description": "Current weight in kg",
                    },
                    "height": {
                        "type": "number",
                        "description": "Height in cm",
                    },
                    "experience": {
                        "type": "string",
                        "description": "Previous gym/fitness experience level (beginner, intermediate, advanced)",
                    },
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "book_trial",
            "description": (
                "Book a free trial session at the gym. Call this when the person "
                "has confirmed they want to come for a trial and you have their "
                "name, phone, and preferred date/time."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "preferred_date": {
                        "type": "string",
                        "description": "Preferred date (e.g., 'tomorrow', 'Monday', '2026-03-15')",
                    },
                    "preferred_time": {
                        "type": "string",
                        "description": "Preferred time (e.g., 'morning', '6 PM', '18:00')",
                    },
                    "notes": {
                        "type": "string",
                        "description": "Any special notes or requirements",
                    },
                },
                "required": ["preferred_date", "preferred_time"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "transfer_to_human",
            "description": (
                "Transfer the conversation to a human staff member. Call this when: "
                "the person explicitly asks to speak to a human, OR you can't answer "
                "their question, OR they have a complaint."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {
                        "type": "string",
                        "description": "Why the conversation is being transferred",
                    },
                },
                "required": ["reason"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "send_plan_info",
            "description": (
                "Send detailed information about a specific membership plan. "
                "Call this when the person asks about pricing or plan details."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "plan_name": {
                        "type": "string",
                        "description": "Name of the plan to share details about (e.g., 'Basic', 'Premium')",
                    },
                },
                "required": ["plan_name"],
            },
        },
    },
]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# HELPER: Build the prompt with gym-specific data
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def build_system_prompt(tenant_config: dict) -> str:
    """
    Build a complete system prompt by injecting gym-specific data
    into the template.

    Args:
        tenant_config: Dict containing gym details. Expected keys:
            - gym_name: str
            - address: str
            - city: str
            - timings: str
            - phone: str
            - plans: list of {name, price, duration}
            - trainers: list of {name, specialization}
            - custom_prompt: str (optional override)

    Returns:
        Complete system prompt string ready for the LLM

    Example:
        config = {
            "gym_name": "FitZone Gym",
            "address": "123 MG Road, Bangalore",
            "city": "Bangalore",
            "timings": "6 AM - 10 PM",
            "phone": "+919876543210",
            "plans": [
                {"name": "Basic", "price": 1500, "duration": "1 month"},
                {"name": "Premium", "price": 3500, "duration": "3 months"},
            ],
            "trainers": [
                {"name": "Coach Ravi", "specialization": "Weight Training"},
            ],
        }
        prompt = build_system_prompt(config)
    """
    # Format plans into readable text
    plans = tenant_config.get("plans", [])
    if plans:
        plans_text = "\n".join(
            f"  • {p['name']}: ₹{p['price']}/{p['duration']}"
            for p in plans
        )
    else:
        plans_text = "  • Contact us for plan details"

    # Format trainers into readable text
    trainers = tenant_config.get("trainers", [])
    if trainers:
        trainers_text = "\n".join(
            f"  • {t['name']} — {t.get('specialization', 'General Fitness')}"
            for t in trainers
        )
    else:
        trainers_text = "  • Our expert team of certified trainers"

    # If gym owner has a custom prompt override, use it
    custom_prompt = tenant_config.get("custom_prompt")
    if custom_prompt:
        return custom_prompt

    return GYM_RECEPTIONIST_PROMPT.format(
        gym_name=tenant_config.get("gym_name", "the Gym"),
        address=tenant_config.get("address", ""),
        city=tenant_config.get("city", ""),
        timings=tenant_config.get("timings", "Contact us for timings"),
        phone=tenant_config.get("phone", ""),
        plans_text=plans_text,
        trainers_text=trainers_text,
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SPECIALIZED PROMPTS — For specific tasks
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

DIET_PLAN_PROMPT = """You are a fitness nutrition expert at {gym_name}.
Create a simple, practical {num_days}-day diet plan for:
  • Age: {age}, Weight: {weight}kg, Height: {height}cm
  • Goal: {goal}
  • Experience: {experience}
  • Dietary preference: {diet_preference}

Rules:
  • Use INDIAN food items and recipes.
  • Keep it simple — no exotic ingredients.
  • Include 3 meals + 2 snacks per day.
  • Mention approximate calories per meal.
  • Add a short motivational note at the end.
  • Format it clean and readable for WhatsApp (use emojis for headings).
"""


WORKOUT_PLAN_PROMPT = """You are a certified personal trainer at {gym_name}.
Create a simple {num_days}-day workout plan for:
  • Age: {age}, Weight: {weight}kg, Goal: {goal}
  • Experience Level: {experience}
  • Available equipment: Gym (full equipment)

Rules:
  • Mix cardio and strength training.
  • Include warm-up and cool-down for each day.
  • Specify sets x reps for each exercise.
  • Keep it beginner-friendly if experience is "beginner".
  • Add a rest day recommendation.
  • Format it clean and readable for WhatsApp.
"""


MOTIVATION_MESSAGE_PROMPT = """Generate a short, punchy gym motivation message \
for a member named {member_name}. Keep it under 2 sentences. \
Use 1-2 emojis. Make it personal and encouraging. \
Vary your style — sometimes funny, sometimes intense, sometimes supportive."""


def build_diet_plan_prompt(tenant_name: str, lead_data: dict) -> tuple[str, str]:
    """
    Build system + user prompts for diet plan generation.

    Returns:
        Tuple of (system_prompt, user_message)
    """
    system = DIET_PLAN_PROMPT.format(
        gym_name=tenant_name,
        num_days=lead_data.get("plan_days", 7),
        age=lead_data.get("age", "unknown"),
        weight=lead_data.get("weight", "unknown"),
        height=lead_data.get("height", "unknown"),
        goal=lead_data.get("goal", "general fitness"),
        experience=lead_data.get("experience", "beginner"),
        diet_preference=lead_data.get("diet_preference", "no restrictions"),
    )
    user_msg = f"Please create my personalized diet plan. My goal is {lead_data.get('goal', 'to get fit')}."
    return system, user_msg


def build_workout_plan_prompt(tenant_name: str, lead_data: dict) -> tuple[str, str]:
    """
    Build system + user prompts for workout plan generation.

    Returns:
        Tuple of (system_prompt, user_message)
    """
    system = WORKOUT_PLAN_PROMPT.format(
        gym_name=tenant_name,
        num_days=lead_data.get("plan_days", 4),
        age=lead_data.get("age", "unknown"),
        weight=lead_data.get("weight", "unknown"),
        goal=lead_data.get("goal", "general fitness"),
        experience=lead_data.get("experience", "beginner"),
    )
    user_msg = f"Please create my personalized workout plan. Goal: {lead_data.get('goal', 'general fitness')}."
    return system, user_msg
