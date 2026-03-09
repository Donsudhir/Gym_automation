"""
Alembic env.py — configures how migrations run.

💡 LEARNING: Alembic is the migration tool for SQLAlchemy.
   It tracks DB schema changes like Git tracks code changes.
   When you add a new column or table, you generate a migration
   file and run it — the DB updates without losing data.
"""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from app.core.config import settings
from app.core.database import Base

# Import ALL models so Alembic can detect them
from app.models.tenant import Tenant  # noqa
from app.models.user import User  # noqa
from app.models.lead import Lead  # noqa
from app.models.member import Member  # noqa
from app.models.trainer import Trainer  # noqa
from app.models.conversation import Conversation  # noqa
from app.models.booking import Booking  # noqa
from app.models.message_log import MessageLog  # noqa
from app.models.automation import Automation  # noqa
from app.models.progress_log import ProgressLog  # noqa
from app.models.follow_up import FollowUpSequence, FollowUpTask  # noqa

config = context.config

# Override DB URL from settings (so .env is the single source of truth)
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL.replace("+asyncpg", ""))

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode — generates SQL without connecting."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection):
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations():
    """Run migrations in 'online' mode with async engine."""
    configuration = config.get_section(config.config_ini_section)
    configuration["sqlalchemy.url"] = settings.DATABASE_URL
    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations online."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
