"""
Import all models here so SQLAlchemy registers all relationships
at startup. Without this, lazy string references like
relationship("Lead") would fail because the Lead class isn't loaded yet.
"""

from app.models.tenant import Tenant  # noqa: F401
from app.models.user import User  # noqa: F401
from app.models.lead import Lead  # noqa: F401
from app.models.member import Member  # noqa: F401
from app.models.trainer import Trainer  # noqa: F401
from app.models.conversation import Conversation  # noqa: F401
from app.models.booking import Booking  # noqa: F401
from app.models.message_log import MessageLog  # noqa: F401
from app.models.automation import Automation  # noqa: F401
from app.models.progress_log import ProgressLog  # noqa: F401
from app.models.follow_up import FollowUpSequence, FollowUpTask  # noqa: F401
