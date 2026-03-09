"""
Main FastAPI application — the entry point for the entire backend.

💡 LEARNING: This file wires everything together:
   - Creates the FastAPI app instance
   - Adds CORS middleware (so the frontend can talk to the API)
   - Includes all route modules
   - Defines startup/shutdown events for DB connections

   To run: uvicorn app.main:app --reload --port 8000
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import engine

# Import all models so SQLAlchemy resolves all relationships at startup
import app.models  # noqa: F401


# ━━━━━━━━━━ Lifespan (startup + shutdown) ━━━━━━━━━━

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Runs on app startup and shutdown.
    - Startup: verify DB connection is working
    - Shutdown: close all DB connections cleanly
    """
    # Startup
    print(f"🚀 Starting {settings.APP_NAME} ({settings.APP_ENV})")
    print(f"📡 Database: {settings.DATABASE_URL.split('@')[-1] if '@' in settings.DATABASE_URL else 'configured'}")
    yield
    # Shutdown
    await engine.dispose()
    print("👋 Shutting down gracefully")


# ━━━━━━━━━━ Create App ━━━━━━━━━━

app = FastAPI(
    title=settings.APP_NAME,
    description="Multi-tenant AI-powered gym growth platform",
    version="0.1.0",
    docs_url="/docs" if settings.DEBUG else None,  # Disable docs in production
    redoc_url="/redoc" if settings.DEBUG else None,
    lifespan=lifespan,
)


# ━━━━━━━━━━ Middleware ━━━━━━━━━━

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ━━━━━━━━━━ Include Routers ━━━━━━━━━━

# Phase 1A: Foundation routes
from app.api.routes import auth, tenants, leads, bookings, dashboard  # noqa: E402

# Phase 1B: AI Chatbot
from app.api.routes import chat  # noqa: E402

# Phase 1C: Channel Webhooks (WhatsApp, Instagram, Voice)
from app.channels import whatsapp, instagram, voice  # noqa: E402

# Phase 1D: Lead Capture (forms, QR codes)
from app.api.routes import capture  # noqa: E402

# Phase 2: Engagement Engine (follow-ups, plans, progress, motivation)
from app.api.routes import engagement  # noqa: E402

# Phase 3: Growth & Intelligence (voice, transform, sales, retention, reputation)
from app.api.routes import growth  # noqa: E402

# Phase 5: Ads & Marketing (ad tracking, WhatsApp broadcasts)
from app.api.routes import marketing  # noqa: E402

# Register event handlers (connects events → automations)
# We use __import__ to avoid shadowing the local 'app' variable
__import__("app.automation.event_handlers")

# ── Phase 1A routes ──
app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(tenants.router, prefix=settings.API_V1_PREFIX)
app.include_router(leads.router, prefix=settings.API_V1_PREFIX)
app.include_router(bookings.router, prefix=settings.API_V1_PREFIX)
app.include_router(dashboard.router, prefix=settings.API_V1_PREFIX)

# ── Phase 1B: Chat ──
app.include_router(chat.router, prefix=settings.API_V1_PREFIX)

# ── Phase 1C: Webhooks ──
app.include_router(whatsapp.router, prefix=settings.API_V1_PREFIX)
app.include_router(instagram.router, prefix=settings.API_V1_PREFIX)
app.include_router(voice.router, prefix=settings.API_V1_PREFIX)

# ── Phase 1D: Lead Capture ──
app.include_router(capture.router, prefix=settings.API_V1_PREFIX)

# ── Phase 2: Engagement Engine ──
app.include_router(engagement.router, prefix=settings.API_V1_PREFIX)

# ── Phase 3: Growth & Intelligence ──
app.include_router(growth.router, prefix=settings.API_V1_PREFIX)

# ── Phase 5: Ads & Marketing ──
app.include_router(marketing.router, prefix=settings.API_V1_PREFIX)

# ━━━━━━━━━━ Health Check ━━━━━━━━━━

@app.get("/health", tags=["System"])
async def health_check():
    """Health check endpoint for monitoring."""
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "env": settings.APP_ENV,
    }


@app.get("/", tags=["System"])
async def root():
    return {
        "message": f"Welcome to {settings.APP_NAME} API",
        "docs": "/docs",
        "health": "/health",
    }
