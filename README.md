# ResolveAI

ResolveAI is an AI-powered customer support platform. It combines a Next.js dashboard with a FastAPI backend to manage conversations, tickets, knowledge-base documents, and AI-assisted replies. The platform uses retrieval-augmented generation (RAG) to ground AI answers in uploaded PDF and TXT documents, classifies tickets with confidence and review flags, and requires human approval before AI replies are sent.

## Highlights

- Multi-tenant companies with owner, admin, agent, and viewer roles.
- Secure JWT authentication with token revocation and mandatory password updates.
- PDF and TXT knowledge uploads with text extraction, chunking, and pgvector search.
- Grounded AI replies with citations and human approval.
- Ticket classification with confidence, urgency, and review indicators.
- Distributed login throttling across IP and account dimensions.
- Health checks, audit-friendly validation errors, and security headers.

## Architecture

```mermaid
flowchart LR
    Browser["Browser / Next.js UI"] --> Next["Next.js App Router"]
    Next --> API["FastAPI API"]
    API --> Auth["Auth and permissions"]
    API --> Conversations["Conversations and tickets"]
    API --> Knowledge["Knowledge ingestion"]
    Knowledge --> Storage["Local file storage"]
    Knowledge --> Embeddings["Local ONNX embeddings"]
    Knowledge --> Postgres["PostgreSQL + pgvector"]
    Conversations --> Postgres
    API --> AI["OpenAI-compatible AI provider"]
```

## Tech stack

- Frontend: Next.js 16, React 19, TypeScript, Tailwind CSS 4, Vitest
- Backend: FastAPI, SQLAlchemy, Alembic, Pydantic, PostgreSQL, pgvector
- AI: OpenAI-compatible chat API plus local ONNX embeddings

## Screenshots

### 1. Signup

![Signup page](docs/screenshots/signup.png)

### 2. Login

![Login page](docs/screenshots/login.png)

### 3. Dashboard

![Dashboard overview](docs/screenshots/dashboard.png)

### 4. Inbox

![Inbox and conversation list](docs/screenshots/inbox.png)

### 5. Conversation Detail with AI Reply

![Conversation detail with AI reply suggestion](docs/screenshots/conversation-detail.png)

### 6. Knowledge Base

![Knowledge upload and search](docs/screenshots/knowledge-base.png)

### 7. Tickets with AI Classification

![Ticket classification](docs/screenshots/tickets.png)

## Prerequisites

- Python 3.11 or newer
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

## Railway volume mount path configuration

Mount a persistent volume at the path set by `KNOWLEDGE_STORAGE_DIR`. The default is `storage/knowledge`. Set the environment variable `KNOWLEDGE_STORAGE_DIR` to the mounted path, for example `/data/knowledge`, and ensure the directory is writable.

## Security notes and limitations

- Passwords are hashed with bcrypt.
- Access tokens are stored in an httpOnly cookie and include a token version for revocation.
- Backend rate limits cover per-IP, per-IP-account, and global per-account failed logins.
- Production requires a strong `JWT_SECRET`, HTTPS, strict `CORS_ORIGINS`, and protected file storage.
- Uploaded files use local disk storage; use durable storage and backups in production.
- AI replies require human approval before sending.
- The demo seed password has no committed default.
- Database migrations must be applied before first run.
