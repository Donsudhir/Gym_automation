# Edit backend/.env
OPENAI_API_KEY=sk-your-actual-key-here# ━━━━━━━━━━━━━━━━━━━━━━━━━

# AI GYM GROWTH SYSTEM

# TECHNICAL BUILD PLAN

# ━━━━━━━━━━━━━━━━━━━━━━━━━

_Complete Architecture, Tech Stack, Timeline & Implementation Blueprint for Building and Selling the Full 20-Service Platform_

> **INTERNAL DOCUMENT — NOT FOR CLIENT DISTRIBUTION**

---

## Table of Contents

1. [System Architecture Overview](#1-system-architecture-overview)
2. [Core Tech Stack](#2-core-tech-stack)
3. [Third-Party Tools & API Costs](#3-third-party-tools--monthly-api-costs-per-gym-client)
4. [Phase 1 — Foundation (Weeks 1–3)](#phase-1--foundation--weeks-13)
   - CRM + Database + Auth
   - AI Chatbot Engine
   - WhatsApp & Instagram Integration
   - Lead Capture System
5. [Phase 2 — Engagement Engine (Weeks 4–6)](#phase-2--engagement-engine--weeks-46)
   - Automated Follow-Up System
   - Trial Booking System
   - Diet & Workout Plan Generator
   - Progress Tracking & Motivation
6. [Phase 3 — Growth & Intelligence (Weeks 7–9)](#phase-3--growth--intelligence--weeks-79)
   - Voice AI Receptionist
   - AI Body Transformation Prediction
   - AI Sales Assistant
   - Referral & Retention Automation
   - Reputation Management
7. [Phase 4 — Frontend & Dashboards (Weeks 10–12)](#phase-4--frontend--dashboards--weeks-1012)
   - Gym Website Builder
   - Landing Page System
   - CRM Dashboard
   - Trainer Dashboard
   - Analytics & Insights
8. [Phase 5 — Ads & Marketing (Weeks 11–13)](#phase-5--ads--marketing--weeks-1113-parallel-with-phase-4)
   - Google Ads Management
   - Instagram Lead Generation
   - WhatsApp Marketing System
9. [Deployment & DevOps](#9-deployment--devops)
10. [Per-Client Onboarding Playbook](#10-per-client-onboarding-playbook)
11. [Estimated Monthly Running Costs](#11-monthly-running-cost--per-gym-client)
12. [How to Package & Sell](#12-how-to-package--sell)

---

## 1. System Architecture Overview

The platform is a **multi-tenant SaaS** — one codebase serves all gym clients. Each gym is a tenant with isolated data.

### High-Level Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                     CLIENT TOUCHPOINTS                       │
│  WhatsApp  │  Instagram  │  Website Chat  │  Phone (Voice)  │
└──────┬──────────┬──────────────┬──────────────┬─────────────┘
       │          │              │              │
       ▼          ▼              ▼              ▼
┌──────────────────────────────────────────────────────────────┐
│                    API GATEWAY (FastAPI)                      │
│         Auth  │  Rate Limiting  │  Tenant Routing            │
└──────────────────────┬───────────────────────────────────────┘
                       │
       ┌───────────────┼───────────────┐
       ▼               ▼               ▼
┌─────────────┐ ┌─────────────┐ ┌─────────────────┐
│  AI Engine  │ │  Automation │ │  Dashboard API  │
│  (LLM +     │ │  Engine     │ │  (REST + WS)    │
│   Chatbot)  │ │  (Celery)   │ │                 │
└──────┬──────┘ └──────┬──────┘ └────────┬────────┘
       │               │                 │
       ▼               ▼                 ▼
┌──────────────────────────────────────────────────────────────┐
│                      DATA LAYER                              │
│  PostgreSQL  │  Redis  │  S3/Minio  │  Vector DB (Pinecone) │
└──────────────────────────────────────────────────────────────┘
```

### Key Design Decisions

- **Multi-tenant:** Single DB with `tenant_id` column on every table. Simple, low-cost, easy to scale.
- **Event-driven:** All actions (lead captured, message received, booking made) emit events → Celery workers process automations asynchronously.
- **Modular:** Each service (chatbot, follow-up, booking, etc.) is a separate Python module. Enable/disable per client based on their package.
- **API-first:** Everything runs through REST APIs so dashboards, mobile apps, or third-party tools can plug in.

---

## 2. Core Tech Stack

| Layer                  | Technology                       | Why This Choice                                              |
| ---------------------- | -------------------------------- | ------------------------------------------------------------ |
| **Backend API**        | Python + FastAPI                 | Async, fast, great for AI workloads, huge ecosystem          |
| **Task Queue**         | Celery + Redis                   | Reliable async jobs for follow-ups, messages, automations    |
| **Database**           | PostgreSQL                       | Rock-solid, multi-tenant friendly, JSONB for flexible fields |
| **Cache / Broker**     | Redis                            | Message broker for Celery + caching + rate limiting          |
| **AI / LLM**           | OpenAI GPT-4o / Claude           | Best conversational quality for chatbot + sales assistant    |
| **Voice AI**           | Vapi.ai / Bland.ai               | Voice cloning + phone call handling out of the box           |
| **WhatsApp API**       | Meta Cloud API (via Twilio/WATI) | Official API, reliable, supports templates                   |
| **Instagram API**      | Meta Graph API + ManyChat        | DM automation, comment triggers                              |
| **Frontend Dashboard** | Next.js + Tailwind CSS           | Fast, modern, SEO-friendly for gym websites too              |
| **Mobile (optional)**  | React Native / Expo              | If you want a gym owner app later                            |
| **File Storage**       | AWS S3 / Cloudflare R2           | Images, transformation photos, documents                     |
| **Image AI**           | Replicate (Stable Diffusion)     | Body transformation predictions                              |
| **Calendar**           | Google Calendar API              | Trial booking + trainer scheduling                           |
| **Payments**           | Razorpay / Stripe                | Membership payments if needed                                |
| **Hosting**            | AWS / Railway / Hetzner          | Start cheap, scale as needed                                 |
| **CI/CD**              | GitHub Actions                   | Auto deploy on push                                          |
| **Monitoring**         | Sentry + Uptime Robot            | Error tracking + uptime alerts                               |

> 💡 _Start with Railway or Hetzner VPS to keep costs under $50/month while you onboard your first 5–10 gyms. Move to AWS when you scale._

---

## 3. Third-Party Tools & Monthly API Costs (Per Gym Client)

| Service                | Provider           | Est. Cost / Month | Notes                       |
| ---------------------- | ------------------ | ----------------- | --------------------------- |
| LLM (Chatbot + Sales)  | OpenAI GPT-4o-mini | ₹800–2,000        | ~50K messages/month         |
| WhatsApp Business API  | WATI / Twilio      | ₹2,000–4,000      | Template + session messages |
| Voice AI Calls         | Vapi.ai / Bland.ai | ₹1,500–5,000      | Pay per minute of calls     |
| Instagram Automation   | ManyChat Pro       | ₹1,200            | DM + comment automation     |
| SMS (optional)         | Twilio             | ₹500–1,000        | Backup channel              |
| Image AI (transform)   | Replicate          | ₹300–800          | Per-image generation        |
| Google Calendar API    | Google             | Free              | Up to quota limits          |
| Email (transactional)  | Resend / Postmark  | Free–₹500         | Confirmations, reports      |
| Hosting (shared infra) | Railway / Hetzner  | ₹300–500          | Split across clients        |
| Domain + SSL           | Cloudflare         | ₹100              | Per gym website             |

> 📊 _Total estimated cost per gym client: **₹6,000–14,000/month**. Charge ₹25,000–75,000/month depending on package → healthy **60–80% margins**._

---

## PHASE 1 — FOUNDATION — Weeks 1–3

**Build the core platform that everything else plugs into.**

---

### 1A. Database Schema + Auth + Multi-Tenancy

Set up PostgreSQL with multi-tenant architecture.

#### Core Tables

| Table           | Key Fields                                                      | Purpose                      |
| --------------- | --------------------------------------------------------------- | ---------------------------- |
| `tenants`       | id, name, slug, plan, settings (JSONB)                          | Each gym is a tenant         |
| `users`         | id, tenant_id, email, role, password_hash                       | Gym owners, trainers, admins |
| `leads`         | id, tenant_id, name, phone, email, source, status, data (JSONB) | All captured leads           |
| `members`       | id, tenant_id, lead_id, plan, start_date, status                | Converted members            |
| `conversations` | id, tenant_id, lead_id, channel, messages (JSONB)               | Chat history                 |
| `bookings`      | id, tenant_id, lead_id, trainer_id, datetime, status            | Trial + session bookings     |
| `automations`   | id, tenant_id, type, trigger, actions (JSONB), active           | Automation rules             |
| `messages_log`  | id, tenant_id, recipient, channel, content, sent_at             | All sent messages            |
| `trainers`      | id, tenant_id, name, specialization, schedule (JSONB)           | Trainer profiles             |

#### Auth

- JWT tokens for API authentication
- Role-based access: `super_admin` (you), `gym_owner`, `trainer`
- API keys for webhook endpoints (WhatsApp, Instagram callbacks)

#### Implementation

- Use SQLAlchemy ORM + Alembic migrations
- Every query automatically filters by `tenant_id` (middleware)
- JSONB fields for flexible data (fitness goals, settings, etc.)

> ⏱ **Estimated time: 3–4 days**

---

### 1B. AI Chatbot Engine (Service #1 — AI Receptionist)

The brain of the whole system. A configurable AI chatbot that handles conversations across all channels.

#### How to Build

**Step 1 — System Prompt Template:**

Create a prompt template per gym:

```
"You are the AI receptionist for {gym_name}. You are friendly, helpful,
 and knowledgeable. Here are the gym details:
 - Timings: {timings}
 - Plans: {plans}
 - Trainers: {trainers}
 Your job is to answer questions, collect lead info, and book trials.
 Always collect: name, phone, age, goal, preferred time.
 When you have all info, confirm and say you'll book a trial."
```

**Step 2 — Conversation State Machine:**

| State              | Action                                 | Transition                |
| ------------------ | -------------------------------------- | ------------------------- |
| GREETING           | Greet user, ask how to help            | → ANSWERING or COLLECTING |
| ANSWERING          | Answer FAQ (price, timing, etc.)       | → COLLECTING              |
| COLLECTING         | Ask for missing lead fields one by one | → QUALIFYING              |
| QUALIFYING         | Confirm details, suggest trial         | → BOOKING                 |
| BOOKING            | Show available slots, confirm booking  | → COMPLETE                |
| OBJECTION_HANDLING | Handle price/time objections           | → BOOKING or FOLLOW_UP    |

**Step 3 — Code Structure:**

```
app/
├── ai/
│   ├── chatbot.py          # Main chatbot class
│   ├── prompts.py          # System prompt templates
│   ├── state_machine.py    # Conversation states
│   ├── extractors.py       # Extract name, phone, goal from text
│   └── llm_client.py       # OpenAI / Claude API wrapper
├── channels/
│   ├── whatsapp.py         # WhatsApp webhook handler
│   ├── instagram.py        # Instagram DM handler
│   ├── webchat.py          # Website widget handler
│   └── voice.py            # Voice AI handler
├── api/
│   ├── routes/
│   ├── middleware/
│   └── deps.py
└── core/
    ├── config.py
    ├── database.py
    └── events.py
```

**Step 4 — LLM Call Pattern:**

```python
async def get_ai_response(tenant_id, lead_id, user_message):
    # 1. Load tenant config (gym name, plans, timings)
    # 2. Load conversation history from DB
    # 3. Build system prompt with tenant config
    # 4. Call OpenAI with function calling enabled
    #    Functions: save_lead_info, book_trial, send_plan
    # 5. If function called → execute it
    # 6. Save message + response to DB
    # 7. Return AI response text
```

> 💡 _Use OpenAI function calling / tool use — the AI decides WHEN to save lead data, book trials, etc. No hardcoded if/else logic needed._

> ⏱ **Estimated time: 5–6 days**

---

### 1C. WhatsApp & Instagram Integration

Connect the chatbot to real messaging channels.

#### WhatsApp (via Meta Cloud API or WATI)

- Register a WhatsApp Business Account for each gym client
- Set up webhook URL: `POST /api/v1/webhooks/whatsapp/{tenant_slug}`
- Incoming message → parse → send to AI chatbot → reply via API
- Use message templates for follow-ups (must be pre-approved by Meta)
- Store all messages in `conversations` table

#### Instagram (via Meta Graph API + ManyChat)

- Connect gym's Instagram business account
- ManyChat handles: comment auto-replies, DM triggers, story replies
- For deeper AI: webhook from ManyChat → your API → AI response → send back
- Comment keyword triggers (e.g., 'price' → auto-DM with details)

#### Website Chat Widget

- Build a simple chat widget (React component) or use Crisp/Tawk.to
- WebSocket connection to your backend for real-time AI responses
- Embed with a single `<script>` tag on any gym website

> ⏱ **Estimated time: 4–5 days**

---

### 1D. Lead Capture System (Service #2)

Every interaction from any channel feeds into one unified lead pipeline.

#### Lead Sources & How They Connect

| Source          | How It Captures                              | Tech                     |
| --------------- | -------------------------------------------- | ------------------------ |
| WhatsApp        | AI chatbot extracts info during conversation | Webhook + AI extraction  |
| Instagram DM    | ManyChat flow + AI chatbot                   | ManyChat API + webhook   |
| Website chatbot | Same AI engine, web channel                  | WebSocket + AI           |
| Website form    | Standard form submission                     | Next.js form → API       |
| Google Ads      | Click → landing page → chatbot               | UTM tracking + chatbot   |
| Instagram Ads   | Click → landing page or DM flow              | UTM + ManyChat           |
| Walk-in QR      | QR code → short form on phone                | QR → mobile landing page |

#### QR Code System

- Generate unique QR per gym: links to `/join/{tenant_slug}`
- Mobile-optimized page with quick form (name, phone, goal)
- Auto-assigns `source='walk_in'` in lead record
- Print QR on standee for gym entrance

> ⏱ **Estimated time: 2–3 days**

---

## PHASE 2 — ENGAGEMENT ENGINE — Weeks 4–6

**Build the systems that nurture leads and convert them into members.**

---

### 2A. Automated Follow-Up System (Service #3)

#### How It Works

1. Lead is captured → event emitted: `'lead.created'`
2. Celery worker picks up event → creates a follow-up schedule
3. Scheduled messages sent via WhatsApp at Day 1, 3, 7, 14
4. If lead replies at any point → AI chatbot takes over
5. If lead books trial → follow-up sequence stops
6. All configurable per gym via CRM dashboard

#### Implementation

- Celery Beat for scheduling (runs every hour, checks what needs sending)
- Follow-up templates stored in DB per tenant (customizable)
- Template variables: `{name}`, `{gym_name}`, `{offer}`, `{trial_link}`
- Status tracking: `scheduled → sent → replied → converted / expired`
- WhatsApp message templates (pre-approved) for each follow-up step

#### Database

```sql
Table: follow_up_sequences
  id, tenant_id, name, steps (JSONB)
  steps = [
    {day: 1, template: 'welcome', channel: 'whatsapp'},
    {day: 3, template: 'offer', channel: 'whatsapp'},
    {day: 7, template: 'reminder', channel: 'whatsapp'},
  ]

Table: follow_up_tasks
  id, sequence_id, lead_id, step_index, scheduled_at, sent_at, status
```

> ⏱ **Estimated time: 3–4 days**

---

### 2B. Smart Trial Booking System (Service #4)

#### Implementation

- Trainers set availability in dashboard (weekly recurring slots)
- Stored as `trainer_availability` table: `trainer_id, day_of_week, start_time, end_time`
- When AI decides to book → call `book_trial()` function:
  1. Check available slots for requested date/time
  2. Create booking record
  3. Create Google Calendar event (via Google Calendar API)
  4. Send confirmation message via WhatsApp
  5. Schedule reminders (24h before + 2h before) via Celery

#### Google Calendar Integration

- OAuth2 flow: gym owner connects their Google account in dashboard
- Store refresh token per tenant
- Create events with attendees (trainer + lead)
- Calendar webhook for cancellation detection

> ⏱ **Estimated time: 3–4 days**

---

### 2C. Instant Diet & Workout Plan Generator (Service #5)

#### Implementation

```python
async def generate_starter_plan(lead_data):
    prompt = f'''
    Create a simple 4-day workout plan and daily diet plan for:
    Age: {lead_data.age}, Weight: {lead_data.weight}kg
    Height: {lead_data.height}cm, Goal: {lead_data.goal}
    Experience: {lead_data.experience}
    Keep it simple and motivating. Format as a clean message.
    '''
    plan = await openai_call(prompt)
    # Save plan to DB
    # Send via WhatsApp as formatted message
    # Optionally generate a PDF version
```

- **Trigger:** automatically after lead data is fully collected
- Use GPT-4o-mini (cheap + fast) for plan generation
- Store generated plans in a `plans` table for the trainer to review/edit later
- Send as WhatsApp message (formatted text) or PDF attachment
- Gym owner can set default plan templates in dashboard as starting points

> ⏱ **Estimated time: 2–3 days**

---

### 2D. Progress Tracking & Motivation Messages (Services #7 & #8)

#### Progress Tracking

- Members send weight/photo via WhatsApp → AI detects it's a progress update
- Store in `progress_logs` table: `member_id, date, weight, photo_url, notes`
- AI generates response: _"Great work! You've lost X kg in Y weeks!"_
- Trainer dashboard shows progress graphs per client

#### Motivation Messages

- Celery Beat job: daily at configurable time (e.g., 7 AM)
- Pool of 50+ motivation messages stored in DB
- Random selection + personalization with member name
- Send via WhatsApp broadcast (not individual — uses WhatsApp template)
- Gym owner can add/edit motivation messages via dashboard

> ⏱ **Estimated time: 2–3 days**

---

## PHASE 3 — GROWTH & INTELLIGENCE — Weeks 7–9

**Advanced AI features that create 'wow' moments and maximize conversions.**

---

### 3A. Voice AI Receptionist (Service #1 — Premium)

#### Implementation

- Use **Vapi.ai** (recommended) or Bland.ai — they handle the hard parts
- **How Vapi.ai works:**
  1. You provide a phone number (Twilio/Vapi number)
  2. Configure the AI assistant with system prompt + gym info
  3. Upload gym owner's voice sample for cloning (Vapi supports this)
  4. Incoming call → Vapi handles speech-to-text → sends to your API → you respond → text-to-speech in cloned voice
  5. Call transcript + extracted data sent to your webhook

#### Your Backend Role

- Webhook endpoint: `POST /api/v1/webhooks/voice/{tenant_slug}`
- Receives call events: `call.started`, `transcription`, `call.ended`
- Same AI chatbot brain processes the conversation
- After call: extract lead data, save to CRM, trigger follow-up

#### Voice Cloning

- During onboarding: record 5–10 min of gym owner speaking
- Upload to Vapi/ElevenLabs → generates voice clone
- All AI calls use this cloned voice → feels personal

> ⏱ **Estimated time: 3–4 days** _(mostly integration, not building from scratch)_

---

### 3B. AI Body Transformation Prediction (Service #6)

#### Implementation

- Use **Replicate API** with a body transformation / image editing model
- **Options:**
  - Stable Diffusion + ControlNet (pose-preserving body editing)
  - Custom fine-tuned model (if you want higher quality)
  - Replicate has community models specifically for body transformation

#### Workflow

1. Client sends photo via WhatsApp
2. AI detects it's a body photo (not just any image)
3. Photo uploaded to S3, URL saved
4. Celery task: call Replicate API with the photo
   - Prompt: _"Show this person with a fit, toned body after 6 months of training"_
   - Use img2img with appropriate strength
5. Generated image saved to S3
6. Send back via WhatsApp with motivational message
7. Save both images (before/after) in member profile

> ⚠️ **Important:** Add disclaimer that images are AI-generated predictions, not guarantees. Be ethical.

> ⏱ **Estimated time: 3–4 days**

---

### 3C. AI Sales Assistant (Service #19)

This is built **INTO** the chatbot — not a separate system. It's a set of behaviors.

#### Implementation

- Add objection-handling instructions to the system prompt:

```
"When a lead says something is too expensive, mention flexible plans.
 When they say they'll think about it, offer a free trial.
 When they ask for discounts, mention current offers.
 Never be pushy. Be helpful and understanding.
 Use urgency naturally: limited slots, current week offer, etc."
```

- Store common objections + responses per tenant in DB (gym owner can customize)
- Include these in the system prompt as few-shot examples
- Track objection types in analytics (helps gym owner understand what stops people)

> ⏱ **Estimated time: 1–2 days** _(it's prompt engineering + DB config)_

---

### 3D. Member Retention & Referral Automation (Services #9 & #10)

#### Retention Detection

- Track member check-ins (gym owner marks attendance OR member checks in via QR)
- Celery Beat daily job: find members with no check-in for X days
- Trigger re-engagement messages based on absence duration

**Rules (configurable per gym):**

```
4 days absent   → Friendly check-in message
10 days absent  → Special offer + trainer follow-up
20 days absent  → Personal call from gym owner (notification sent)
Membership expiring in 7 days → Renewal reminder
```

#### Referral System

- Generate unique referral link per member: `/join/{tenant}?ref={member_code}`
- When new lead signs up via referral link → `referrer_id` saved
- When referred lead converts → auto-send reward message to referrer
- Track referrals in member profile + dashboard analytics

> ⏱ **Estimated time: 3–4 days**

---

### 3E. Reputation Management (Service #18)

#### Implementation

- Celery job: after member completes 2 weeks, send review request
- Message includes direct Google Maps review link for the gym
- If member responds positively in chat → send review link
- If member responds negatively → alert gym owner (don't send review link)
- Track review requests sent vs. reviews received in analytics

> ⏱ **Estimated time: 1–2 days**

---

## PHASE 4 — FRONTEND & DASHBOARDS — Weeks 10–12

**Build the visual layer — websites, dashboards, and analytics.**

---

### 4A. Gym Website Builder (Service #11)

#### Approach: Template-Based System

- Build 3–5 professional gym website templates in Next.js
- Each template pulls content dynamically from tenant config in DB
- Gym owner fills in details via dashboard: name, photos, plans, trainers, testimonials
- Website auto-generates from their data

#### Pages per Template

| Page             | Content Source               | Special Features                      |
| ---------------- | ---------------------------- | ------------------------------------- |
| Home             | Tenant config + hero images  | AI chatbot widget embedded            |
| Membership Plans | Plans table in DB            | CTA buttons → chatbot or form         |
| Trainers         | Trainers table in DB         | Photos, specializations, availability |
| Transformations  | Member before/after photos   | Gallery with filters                  |
| Testimonials     | Reviews collected via system | Auto-populated from Google reviews    |
| Contact          | Tenant config (address, map) | Embedded Google Maps                  |
| Free Trial       | Booking system integration   | Inline booking form / chatbot         |

#### Deployment

- Each gym gets a subdomain: `gymname.yourplatform.com`
- OR custom domain pointing via CNAME
- Deployed on Vercel (free for multiple projects) or self-hosted

> ⏱ **Estimated time: 6–8 days** for template system. Each new gym: **1–2 hours** to configure.

---

### 4B. Landing Page for Ads (Service #12)

#### Implementation

- Build 2–3 high-converting landing page templates
- Structure: **Hero → Pain points → Transformation gallery → Offer → CTA**
- CTA options: "Book Free Trial" (chatbot) or "WhatsApp Us" (click-to-chat)
- UTM parameter tracking: `?utm_source=google&utm_campaign=weight_loss`
- Conversion pixels: Meta Pixel + Google Ads conversion tag
- A/B test ready: swap headlines, images, CTAs per variant

> ⏱ **Estimated time: 3–4 days**

---

### 4C. CRM Dashboard for Gym Owners (Service #15)

**Tech:** Next.js + Tailwind + shadcn/ui components

#### Dashboard Sections

| Section       | What It Shows                        | Key Actions                             |
| ------------- | ------------------------------------ | --------------------------------------- |
| Overview      | Today's leads, bookings, conversions | Quick stats cards + trend graph         |
| Leads         | All leads with status, source, date  | Filter, search, assign to trainer       |
| Bookings      | Trial sessions scheduled             | Confirm, cancel, reschedule             |
| Members       | Active members, plans, renewal dates | View profile, track payments            |
| Follow-Ups    | Pending + completed follow-ups       | Manual follow-up, edit sequences        |
| Conversations | All chatbot conversations            | Read, take over from AI, reply manually |
| Settings      | Gym info, timings, plans, templates  | Edit all configurable content           |
| Automations   | Active automation rules              | Enable/disable, edit triggers           |

#### API Endpoints Needed

```
GET  /api/v1/dashboard/stats          → Overview numbers
GET  /api/v1/leads?status=&source=     → Leads list
GET  /api/v1/leads/{id}               → Lead detail
GET  /api/v1/bookings?date=           → Bookings
GET  /api/v1/members                  → Members list
GET  /api/v1/conversations            → Chat history
POST /api/v1/messages/send            → Manual message
PUT  /api/v1/settings                 → Update gym config
GET  /api/v1/analytics/...            → Charts data
```

> ⏱ **Estimated time: 7–8 days**

---

### 4D. Trainer Dashboard (Service #16)

A stripped-down view of the CRM for trainers.

- **My Clients:** assigned members with goals, progress, diet plans
- **My Schedule:** today's sessions, upcoming bookings
- **Client Progress:** weight logs, progress photos, milestones
- **Diet Plans:** view/edit plans generated by AI
- **Notifications:** new client assigned, session booked, client message

> ⏱ **Estimated time: 3–4 days** _(reuses CRM components)_

---

### 4E. Analytics & Growth Insights (Service #20)

#### Dashboard Charts

- **Lead funnel:** Leads → Trials → Conversions (bar chart)
- **Lead sources** pie chart (Google vs Instagram vs WhatsApp vs Walk-in)
- **Revenue trend** line (monthly)
- **Retention rate** over time
- **Best performing ad campaigns**
- **Chatbot performance:** response rate, avg conversation length, conversion rate

#### Tech

- Use Recharts or Chart.js in the Next.js dashboard
- Backend aggregation queries on PostgreSQL (materialized views for speed)
- Weekly email summary to gym owner (generated by Celery + Resend)

> ⏱ **Estimated time: 4–5 days**

---

## PHASE 5 — ADS & MARKETING — Weeks 11–13 (parallel with Phase 4)

**Ads management is more service than code — but you need tracking infrastructure.**

---

### 5A. Google Ads Management (Service #13)

**This is a managed service, not a product you build. But you need:**

- Google Ads account setup per gym (or MCC — manager account for all gyms)
- Conversion tracking: install Google tag on landing page + thank-you page
- API integration: Google Ads API → pull spend, clicks, conversions into your dashboard
- UTM parameters on all ad links for source tracking

#### Campaign Templates (save time across gyms)

| Campaign          | Keywords                          | Ad Copy                          | Landing Page             |
| ----------------- | --------------------------------- | -------------------------------- | ------------------------ |
| Local Search      | gym near me, best gym in [city]   | Join [Gym] — Free Trial Today!   | Trial booking page       |
| Weight Loss       | weight loss gym, lose weight fast | Lose 5kg in 8 Weeks — Free Trial | Weight loss landing page |
| Personal Training | personal trainer near me          | Expert Trainers — Book a Session | Trainer showcase page    |

> 📊 _Show ad performance (spend, leads, cost-per-lead) in the gym owner's CRM dashboard._

> ⏱ **Estimated time: 2–3 days** for tracking setup. Ongoing: ~2 hrs/week per gym for management.

---

### 5B. Instagram Lead Generation (Service #14)

#### Implementation

- **ManyChat:** set up automation flows per gym
- Comment trigger: keyword (e.g., 'price', 'info') → auto-DM with chatbot link
- Story reply automation: story mention → DM flow
- Ad campaign: Instagram ads → landing page or DM flow
- Lead data from ManyChat → webhook → your API → CRM

#### ManyChat Flow Structure

```
Comment 'price' on post
  → Auto-comment reply: 'Check your DM! 💪'
  → DM: 'Hey {name}! Here are our plans:'
  → Show plan options (buttons)
  → User selects → Ask for phone number
  → Lead captured → webhook to your API
  → AI follow-up begins
```

> ⏱ **Estimated time: 2–3 days** per gym for ManyChat setup. Template flows reusable.

---

### 5C. WhatsApp Marketing System (Service #17)

#### Implementation

- WhatsApp Business API broadcast feature (not regular WhatsApp)
- **Message templates:** pre-approve 10–15 templates for common messages:
  - New offer announcement
  - Transformation story share
  - Challenge invitation
  - Seasonal discount
- **Dashboard UI:** gym owner selects template, picks audience segment, sends
- **Audience segments:** all members, new members (< 30 days), inactive, specific plan
- **Schedule sends:** pick date/time, Celery executes at scheduled time

> ⏱ **Estimated time: 3–4 days**

---

## 9. Deployment & DevOps

### Recommended Setup (Start Lean)

| Component         | Where to Host                         | Monthly Cost |
| ----------------- | ------------------------------------- | ------------ |
| FastAPI Backend   | Railway / Hetzner VPS (4GB RAM)       | ₹1,500–2,500 |
| PostgreSQL        | Railway managed / Neon.tech free tier | Free–₹500    |
| Redis             | Railway managed / Upstash free tier   | Free–₹300    |
| Celery Workers    | Same VPS as backend                   | Included     |
| Next.js Dashboard | Vercel (free tier)                    | Free         |
| Gym Websites      | Vercel (free per project)             | Free         |
| File Storage      | Cloudflare R2 (10GB free)             | Free–₹200    |
| Domain + SSL      | Cloudflare                            | ₹100/domain  |
| Monitoring        | Sentry free tier + Uptime Robot       | Free         |

> 💰 _Total infrastructure cost to start: **₹2,000–4,000/month**. Supports 10+ gym clients easily._

### CI/CD Pipeline

```
GitHub repo → Push to main → GitHub Actions:
  1. Run tests (pytest)
  2. Build Docker image
  3. Deploy to Railway / VPS via SSH
  4. Run DB migrations (alembic upgrade head)
  5. Restart Celery workers
  6. Vercel auto-deploys frontend on push
```

### Folder Structure (Full Project)

```
ai-gym-platform/
├── backend/
│   ├── app/
│   │   ├── ai/                    # Chatbot, prompts, LLM client
│   │   ├── api/
│   │   │   ├── routes/            # All API endpoints
│   │   │   ├── middleware/         # Auth, tenant, rate limiting
│   │   │   └── deps.py            # Dependency injection
│   │   ├── automation/            # Follow-ups, retention, referrals
│   │   ├── channels/              # WhatsApp, Instagram, voice, web
│   │   ├── core/                  # Config, DB, events, security
│   │   ├── models/                # SQLAlchemy models
│   │   ├── schemas/               # Pydantic schemas
│   │   ├── services/              # Business logic
│   │   ├── tasks/                 # Celery tasks
│   │   └── main.py
│   ├── alembic/                   # DB migrations
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
├── dashboard/                     # Next.js CRM dashboard
│   ├── src/
│   │   ├── app/                   # App router pages
│   │   ├── components/            # UI components
│   │   ├── lib/                   # API client, utils
│   │   └── hooks/                 # Custom hooks
│   └── package.json
├── website-templates/             # Gym website templates
│   ├── template-1/
│   ├── template-2/
│   └── template-3/
├── landing-pages/                 # Ad landing page templates
├── docker-compose.yml
├── .github/workflows/deploy.yml
└── README.md
```

---

## 10. Per-Client Onboarding Playbook

When you sign a new gym client, follow this checklist:

| Step | Task                                                      | Time    | Who Does It     |
| ---- | --------------------------------------------------------- | ------- | --------------- |
| 1    | Collect gym info: name, address, timings, plans, trainers | 30 min  | You (call/form) |
| 2    | Create tenant in your system + configure settings         | 15 min  | You             |
| 3    | Set up WhatsApp Business for their number                 | 1–2 hrs | You             |
| 4    | Connect their Instagram to ManyChat                       | 30 min  | You + gym owner |
| 5    | Record gym owner's voice (for voice AI)                   | 30 min  | Gym owner       |
| 6    | Configure AI chatbot with their gym details               | 30 min  | You             |
| 7    | Set up follow-up sequences                                | 30 min  | You             |
| 8    | Deploy gym website from template                          | 1–2 hrs | You             |
| 9    | Create landing pages for ads                              | 1 hr    | You             |
| 10   | Set up Google Ads + Instagram Ads                         | 2–3 hrs | You             |
| 11   | Install QR code standee at gym                            | 15 min  | Gym owner       |
| 12   | Train gym owner on dashboard (screen share)               | 30 min  | You             |
| 13   | Go live + monitor for 48 hrs                              | Ongoing | You             |

> ⏱ _Total onboarding time: **~8–12 hours per gym**. After first 3 gyms, you'll streamline this to **4–6 hours**._

---

## 11. Monthly Running Cost — Per Gym Client

| Item                         | Low Estimate | High Estimate |
| ---------------------------- | ------------ | ------------- |
| OpenAI API (chatbot + plans) | ₹800         | ₹2,000        |
| WhatsApp Business API        | ₹2,000       | ₹4,000        |
| Voice AI (Vapi/Bland)        | ₹1,500       | ₹5,000        |
| ManyChat (Instagram)         | ₹1,200       | ₹1,200        |
| Replicate (body transform)   | ₹300         | ₹800          |
| Shared hosting infra         | ₹300         | ₹500          |
| Domain + misc                | ₹100         | ₹200          |
| **TOTAL PER GYM**            | **₹6,200**   | **₹13,700**   |

### Your Revenue vs. Cost

| Package     | You Charge     | Your Cost      | Profit / Gym / Month |
| ----------- | -------------- | -------------- | -------------------- |
| **Basic**   | ₹15,000–25,000 | ₹4,000–6,000   | ₹11,000–19,000       |
| **Growth**  | ₹30,000–45,000 | ₹7,000–10,000  | ₹23,000–35,000       |
| **Premium** | ₹50,000–75,000 | ₹10,000–14,000 | ₹40,000–61,000       |

> 🎯 _With just 5 Premium clients: **₹2,00,000–3,00,000/month profit**. With 10 Growth clients: **₹2,30,000–3,50,000/month profit**._

---

## 12. How to Package & Sell

### Pricing Strategy

Charge a **one-time setup fee** + **monthly recurring:**

|                 | 🚀 Basic         | 📈 Growth        | 👑 Premium        |
| --------------- | ---------------- | ---------------- | ----------------- |
| **Setup Fee**   | ₹15,000–25,000   | ₹30,000–50,000   | ₹50,000–1,00,000  |
| **Monthly Fee** | ₹15,000–25,000   | ₹30,000–45,000   | ₹50,000–75,000    |
| **Contract**    | 3 months minimum | 6 months minimum | 12 months minimum |

### Sales Approach

#### Step 1 — Get the First 3 Clients

- Offer Basic package at 50% discount to 3 local gyms
- Use them as case studies + testimonials
- Promise: _"If I don't get you 30 leads in 30 days, you don't pay"_

#### Step 2 — Build Case Studies

- Track: leads generated, trials booked, members converted
- Screenshot CRM dashboards (with permission)
- Before/after: _"Before us: 10 leads/month. After: 80 leads/month"_

#### Step 3 — Scale with Content

- Post gym marketing tips on Instagram/LinkedIn
- Show behind-the-scenes of AI chatbot conversations
- Run targeted ads to gym owners in your city
- Cold DM gym owners on Instagram with a value-first approach

#### Step 4 — Upsell Existing Clients

- Start them on Basic → show results → upgrade to Growth/Premium
- Monthly review calls: show analytics, suggest upgrades

### What to Say in the Sales Pitch

**Don't sell technology. Sell outcomes:**

> → _"How many leads did you get last month? How many converted? We typically 3× that number."_

> → _"Your competitors are already using AI to respond to inquiries in seconds. Right now, you're losing leads to them."_

> → _"Imagine never having to answer 'what are your timings?' again. Our AI handles that 24/7."_

> → _"We'll set everything up. You focus on training. We handle the marketing and follow-ups."_

---

## Complete Build Timeline

| Phase       | What You Build                                     | Duration    | Milestone                            |
| ----------- | -------------------------------------------------- | ----------- | ------------------------------------ |
| **Phase 1** | DB + Auth + AI Chatbot + WhatsApp + Lead Capture   | Weeks 1–3   | MVP: AI chatbot responds on WhatsApp |
| **Phase 2** | Follow-ups + Trial Booking + Diet Plans + Progress | Weeks 4–6   | Can onboard first paying client      |
| **Phase 3** | Voice AI + Body Transform + Sales AI + Retention   | Weeks 7–9   | Premium features ready               |
| **Phase 4** | Website + Landing Pages + CRM + Trainer Dashboard  | Weeks 10–12 | Full dashboard experience            |
| **Phase 5** | Google Ads + Instagram + WhatsApp Marketing        | Weeks 11–13 | Complete platform 🚀                 |

> 🔑 **KEY INSIGHT:** You can start selling after Phase 2 (Week 6). Don't wait for perfection. Ship the Basic package first, collect revenue, then build the rest.

---

<p align="center"><strong>Build fast. Sell faster. Iterate with real client feedback.</strong></p>
