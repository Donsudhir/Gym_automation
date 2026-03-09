"""
Async database engine + session factory.

💡 LEARNING: We use SQLAlchemy 2.0 async style because:
   - FastAPI is async → DB calls shouldn't block the event loop
   - asyncpg is the fastest PostgreSQL driver for Python
   - Session-per-request pattern keeps transactions clean
"""

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

# Create the async engine — this manages the connection pool
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DATABASE_ECHO,  # Log SQL in dev
    pool_size=20,                 # Max persistent connections
    max_overflow=10,              # Extra connections under load
    pool_pre_ping=True,           # Test connections before using
)

# Session factory — creates new sessions for each request
async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,  # Don't expire objects after commit
)


class Base(DeclarativeBase):
    """
    Base class for all SQLAlchemy models.
    All our tables inherit from this.
    """
    pass


async def get_db() -> AsyncSession:
    """
    FastAPI dependency — yields a DB session per request.
    Automatically closes session when request finishes.

    Usage in a route:
        @router.get("/items")
        async def get_items(db: AsyncSession = Depends(get_db)):
            ...
    """
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
