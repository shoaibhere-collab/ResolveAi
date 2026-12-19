# ResolveAI

Multi-tenant AI customer support SaaS. One repository, two independently runnable apps.

## Layout

| Path | Responsibility |
| --- | --- |
| `frontend/` | Next.js + TypeScript. Presentation and transport only — no database access, no secrets, no tenant logic. |
| `backend/` | FastAPI. Owns authentication, authorization, tenant isolation, persistence, and AI calls. |

The frontend talks to the backend only through `/api/v1`. Tenant identity is resolved
server-side from the authenticated principal and is never accepted from the client.

## Status: Phase 1 (scaffold)

This phase creates folder structure and configuration only. Application code, models,
routes, and pages are intentionally not implemented yet.

Placeholders created: `.gitignore`, `.env.example`, `frontend/package.json`,
`frontend/tsconfig.json`, `frontend/next.config.ts`, `backend/requirements.txt`,
`backend/requirements-dev.txt`, `backend/alembic.ini`.

## Setup (not yet executed)

Backend — create the virtual environment from one explicit interpreter path:

```
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt
```

Frontend:

```
cd frontend
npm install
```

Copy `.env.example` to `.env` and replace the placeholder secrets before running anything.

## Demo data (CloudDesk)

Seed a fictional CloudDesk workspace in the local database. The script is safe to
run more than once and does not change existing records.

```
cd backend
.venv/Scripts/python.exe -m scripts.seed_demo
```

Local demo login (fictional credentials, not for production):

- Workspace slug: `clouddesk`
- Email: `demo.owner@clouddesk.test`
- Password: value of `SEED_DEMO_PASSWORD` (required; no default is committed)

## Deferred to later phases

Billing (out of scope entirely), knowledge-base upload, AI provider integration,
`backend/app/middleware`, `backend/app/services/ai`, `backend/scripts`,
`frontend/hooks`, `frontend/middleware.ts`.
