"""
Celery app configuration.

💡 LEARNING: Celery is a task queue — it lets you run things in the background.
   Examples:
   - Send a WhatsApp message (don't block the API response)
   - Schedule a follow-up for 3 days later
   - Generate a diet plan with AI (takes a few seconds)
   - Process a body transformation image

   Celery uses Redis as a "broker" — a message queue that holds tasks
   until a worker picks them up.
"""

from celery import Celery
from celery.schedules import crontab

# Create Celery app — uses Redis as broker and result backend
celery_app = Celery(
    "gym_platform",
    broker="redis://localhost:6379/0",  # Overridden in docker-compose
    backend="redis://localhost:6379/0",
)

celery_app.conf.update(
    # Serialization
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Kolkata",
    enable_utc=True,

    # Task defaults
    task_soft_time_limit=300,  # 5 min soft limit
    task_time_limit=600,       # 10 min hard limit

    # Retry defaults
    task_default_retry_delay=60,  # 1 minute
    task_max_retries=3,
)

# ━━━━━━━━━━ Periodic Tasks (Celery Beat) ━━━━━━━━━━
celery_app.conf.beat_schedule = {
    # Check for follow-ups that need sending — every 30 minutes
    "process-scheduled-follow-ups": {
        "task": "app.tasks.follow_ups.process_scheduled_follow_ups",
        "schedule": crontab(minute="*/30"),
    },
    # Check for inactive members — once daily at 9 AM IST
    "check-member-retention": {
        "task": "app.tasks.retention.check_inactive_members",
        "schedule": crontab(hour=9, minute=0),
    },
    # Send daily motivation messages — 7 AM IST
    "send-motivation-messages": {
        "task": "app.tasks.motivation.send_daily_motivation",
        "schedule": crontab(hour=7, minute=0),
    },
}

# Auto-discover tasks in these modules
celery_app.autodiscover_tasks([
    "app.tasks",
])
