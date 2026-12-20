![ResolveAI banner](docs/resolveai-banner.png)

# ResolveAI

ResolveAI is an AI-powered customer support platform. It combines a Next.js dashboard with a FastAPI backend to manage conversations, tickets, knowledge-base documents, and AI-assisted replies. Retrieval-augmented generation (RAG) grounds AI answers in uploaded PDF and TXT documents. Ticket classification includes confidence and review flags. AI replies require human approval before sending.

**Live demo:** [https://resolveai-iota.vercel.app](https://resolveai-iota.vercel.app)

## Key features

- Multi-tenant workspaces with owner, admin, agent, and viewer roles.
- Secure JWT authentication with token revocation and mandatory password updates.
- PDF and TXT knowledge uploads with text extraction, chunking, and pgvector search.
- Grounded AI replies with citations and human approval.
- Gemini AI replies through an OpenAI-compatible API.
- Inbox and conversation management with messages and AI reply suggestions.
- Ticket classification with confidence, urgency, and review indicators.
- Distributed login throttling across IP and account dimensions.
- Health checks, audit-friendly validation errors, and security headers.

## Architecture

```mermaid
flowchart LR
    Browser["Browser / Next.js UI"] --> Vercel["Vercel frontend"]
    Vercel --> Railway["Railway FastAPI backend"]
    Railway --> Auth["Auth and permissions"]
    Railway --> Conversations["Conversations and tickets"]
    Railway --> Knowledge["Knowledge ingestion"]
    Knowledge --> Storage["Railway volume storage"]
    Knowledge --> Embeddings["Local ONNX embeddings"]
    Knowledge --> Postgres["Railway PostgreSQL + pgvector"]
    Conversations --> Postgres
    Railway --> AI["Gemini AI provider"]
```

## Tech stack

- Frontend: Next.js 16, React 19, TypeScript, Tailwind CSS 4, Vitest
- Backend: FastAPI, SQLAlchemy, Alembic, Pydantic, Python 3.12
- Data: PostgreSQL with pgvector
- AI: Gemini through an OpenAI-compatible API, plus local ONNX embeddings
- Deployment: Vercel frontend, Railway backend, Railway PostgreSQL, Railway persistent volume

## Screenshots

| Signup | Login |
| --- | --- |
| ![Signup page](docs/screenshots/signup.png) | ![Login page](docs/screenshots/login.png) |

| Dashboard | Inbox |
| --- | --- |
| ![Dashboard overview](docs/screenshots/dashboard.png) | ![Inbox and conversation list](docs/screenshots/inbox.png) |

| Conversation detail | Knowledge base |
| --- | --- |
| ![Conversation detail with AI reply suggestion](docs/screenshots/conversation-detail.png) | ![Knowledge upload and search](docs/screenshots/knowledge-base.png) |

| Tickets |
| --- |
| ![Ticket classification](docs/screenshots/tickets.png) |

## Prerequisites

- Python 3.12
- Node.js 20 or newer
- PostgreSQL 16 or newer with pgvector
- A virtual environment in `backend/.venv`

## Local setup

Backend:

```bash
cd backend
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
cp ../.env.example .env
```

Edit `backend/.env` or the repository root `.env` with real local values. The API reads `DATABASE_URL`, `JWT_SECRET`, and `CORS_ORIGINS`.

Frontend:

```bash
cd frontend
npm install
cp ../.env.example .env.local
```

Set `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1` in `frontend/.env.local`.

Run the backend:

```bash
cd backend
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Run the frontend:

```bash
cd frontend
npm run dev
```

Open http://localhost:3000.

## Environment variables

Use `.env.example` as the template. It contains placeholders only. Important variables include:

- `APP_ENV`
- `DATABASE_URL`
- `JWT_SECRET`
- `WIDGET_SESSION_SECRET`
- `CORS_ORIGINS`
- `NEXT_PUBLIC_API_BASE_URL`
- `AI_API_KEY`, `AI_API_BASE`, and `AI_MODEL`
- `KNOWLEDGE_STORAGE_DIR`
- `SEED_DEMO_PASSWORD`

Never commit real `.env` or `frontend/.env.local` files.

## Database migrations

Create a PostgreSQL database, then run:

```bash
cd backend
DATABASE_URL="postgresql+psycopg://user:password@localhost:5432/resolveai" \
  .venv/Scripts/python.exe -m alembic upgrade head
```

## Demo data

Seed a fictional CloudDesk workspace:

```bash
cd backend
SEED_DEMO_PASSWORD="choose-a-local-password" \
  .venv/Scripts/python.exe -m scripts.seed_demo
```

Demo login uses workspace `clouddesk`, email `demo.owner@clouddesk.test`, and the password from `SEED_DEMO_PASSWORD`.

## Deployment

- Frontend: Vercel project `resolveai`, production URL `https://resolveai-iota.vercel.app`.
- Backend: Railway service, public URL `https://backend-production-e49204d2.up.railway.app`.
- Backend start command: `python -m app.main`. It binds `0.0.0.0` and uses `PORT`.
- Database: Railway PostgreSQL with pgvector. Run `alembic upgrade head` before first use.
- Storage: mount a Railway volume at `KNOWLEDGE_STORAGE_DIR`. The default is `storage/knowledge`.
- CORS: set `CORS_ORIGINS` exactly to the frontend origin.
- Frontend API base: `NEXT_PUBLIC_API_BASE_URL=https://backend-production-e49204d2.up.railway.app/api/v1`.

## Testing

Backend:

```bash
cd backend
.venv/Scripts/python.exe -m pytest -q
```

Frontend:

```bash
cd frontend
npm run test
npm run typecheck
npm run lint
npm run build
```

## Security highlights

- Passwords are hashed with bcrypt.
- Access tokens are stored in an httpOnly cookie and include a token version for revocation.
- Backend rate limits cover per-IP, per-IP-account, and global per-account failed logins.
- Production requires a strong `JWT_SECRET`, HTTPS, strict `CORS_ORIGINS`, and protected file storage.
- Knowledge uploads are limited to 10 MiB.
- AI replies require human approval before sending.
- The demo seed password has no committed default.
- Database migrations must be applied before first run.
```

Need maybe not include backend URL? It's public and from verified. Fine.

Now check word count of final? User asked report max 100 words, but this is task not report? We need final message max 100 words. We'll state completed. Need maybe run a check? No code changed. Could verify README renders? Not needed. We can just final. But maybe check markdown syntax quickly? We can run wc. Not needed. We can say "Updated README..." under 100 words.<|end|><|start|>start to=suggest_followups<|channel|>analysis <|constrain|>xml<|message|><rfl:parameter name="followups">
[{"label":"Run frontend build","prompt":"Run the frontend production build and typecheck to confirm the README change did not affect the app."},{"label":"Review README","prompt":"Review the updated README for accuracy and conciseness."}]