# 🏋️ AI Gym Growth System

Multi-tenant SaaS platform that automates gym lead generation, member engagement, and business growth using AI.

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.12+
- Node.js 20+ (for dashboard — Phase 4)

### 1. Start the infrastructure

```bash
docker compose up -d db redis
```

### 2. Set up the backend

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Run database migrations

```bash
cd backend
alembic upgrade head
```

### 4. Start the server

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

### 5. Open API docs

Visit [http://localhost:8000/docs](http://localhost:8000/docs)

## Project Structure

```
├── backend/              # FastAPI backend (Python)
│   ├── app/
│   │   ├── ai/           # Chatbot, LLM client, prompts
│   │   ├── api/          # Routes + middleware
│   │   ├── automation/   # Follow-ups, retention logic
│   │   ├── channels/     # WhatsApp, Instagram, voice
│   │   ├── core/         # Config, DB, auth, events
│   │   ├── models/       # SQLAlchemy DB models
│   │   ├── schemas/      # Pydantic request/response schemas
│   │   ├── services/     # Business logic
│   │   └── tasks/        # Celery background tasks
│   └── alembic/          # Database migrations
├── dashboard/            # Next.js CRM dashboard
├── website-templates/    # Gym website templates
├── landing-pages/        # Ad landing page templates
└── docker-compose.yml    # Infrastructure
```

## Build Phases

- **Phase 1:** Foundation — DB, Auth, AI Chatbot, WhatsApp, Lead Capture
- **Phase 2:** Engagement — Follow-ups, Bookings, Diet Plans, Progress
- **Phase 3:** Growth — Voice AI, Body Transform, Sales AI, Retention
- **Phase 4:** Frontend — Websites, Dashboards, Analytics
- **Phase 5:** Marketing — Google Ads, Instagram, WhatsApp Marketing
