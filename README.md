# ReleaseOps AI

An AI-powered DevOps reliability and release-intelligence platform. This repository is the **MVP vertical-slice**: a LangGraph-orchestrated investigation pipeline, a deterministic release-risk engine, a human-approval gate for any state-changing action, pgvector-backed RAG over runbooks/resolved incidents, and a React dashboard -- wired to **real** GitHub, Gemini, and Telegram integrations (no mock/demo mode; real credentials are required to run it).

See [`docs/SRS.md`](docs/SRS.md) (if present) or the original SRS for the full product spec. This README covers what's actually implemented here.

## Architecture

```
GitHub webhook -> signature verify + dedup -> evidence collection (GitHub connector)
    -> LangGraph investigation (log analysis, change analysis, RAG retrieval,
       deterministic risk scoring, synthesis, action planning, notification)
    -> ProposedAction rows (never auto-executed)
    -> human approval via the API/dashboard -> allowlisted GitHub action
    -> audit trail + Telegram notification + reliability analytics
```

| Layer | Technology |
|---|---|
| Frontend | React + TypeScript + Vite + Tailwind CSS v4 |
| API backend | FastAPI + Pydantic + SQLAlchemy 2.0 |
| Agent orchestration | LangGraph |
| Database | PostgreSQL + pgvector |
| Background jobs | APScheduler (in-process with the API) |
| LLM | Google Gemini |
| External integrations | GitHub REST API, Telegram Bot API |

## Quickstart (Docker Compose)

Requires real credentials for all three integrations -- see **Credentials** below. The backend fails fast at startup if any are missing.

```bash
cp .env.example .env   # then fill in GITHUB_TOKEN, GEMINI_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
docker compose up --build
```

This starts Postgres+pgvector, the FastAPI backend (migrations + demo-data seeding run automatically on boot), and the React frontend.

- Frontend: http://localhost:5173 (or whatever `FRONTEND_PORT` is set to in `.env`)
- API: http://localhost:8000/api/v1 (or `BACKEND_PORT`; interactive docs at `/docs`)

If `5432`/`8000`/`5173` are already in use by something else on your machine, set `DB_PORT` / `BACKEND_PORT` / `FRONTEND_PORT` in `.env` to free ports instead -- only the host-side mapping changes, containers still talk to each other over the internal ports. If you change `BACKEND_PORT` or `FRONTEND_PORT`, also update `VITE_API_BASE_URL` and `CORS_ORIGINS` in `.env` to match (see the comments there).

### Demo accounts

All seeded with password `demo-password-123`:

| Email | Role |
|---|---|
| `developer@releasops.demo` | Developer |
| `sre@releasops.demo` | DevOps / SRE |
| `lead@releasops.demo` | Engineering Lead |
| `admin@releasops.demo` | Administrator |

### Running the end-to-end flow

1. Register the target repository (as `admin@releasops.demo`, via Settings -> Repositories or `POST /api/v1/repositories`) with `external_repo_id` set to its exact `owner/repo` form.
2. Stand up a public tunnel to the backend (e.g. `ngrok http <BACKEND_PORT>`) and configure a webhook on that repo: payload URL `https://<tunnel>/api/v1/webhooks/github`, content type `application/json`, secret matching `GITHUB_WEBHOOK_SECRET`, event **"Workflow runs"** only.
3. Trigger or wait for a failing GitHub Actions run. GitHub POSTs to the webhook; within a few seconds the backend will have collected real evidence, run the full LangGraph investigation (real Gemini), computed a risk-contextualized report, and proposed at least one remediation action.

Alternatively, to investigate an already-failed run without waiting for a new webhook delivery, call `POST /api/v1/incidents/{incident_id}/investigate`, or drive `app.services.investigation_service.investigate_workflow_failure` directly for a one-off run.

Open the frontend, sign in as `sre@releasops.demo`, and you'll see:

1. **Dashboard** -- the new incident, failure-category breakdown, MTTA/MTTR tiles.
2. **Incidents -> incident detail** -- summary, probable causes with confidence, evidence excerpts, related commits, retrieved knowledge (with relevance scores), uncertainty notes, and a feedback widget.
3. **Approvals** -- the proposed GitHub action(s) (e.g. `github_create_issue`), with full parameters, awaiting your approval.
4. Approve one -- a real GitHub issue is created, an audit event is recorded (visible under Settings -> Audit Log as an admin/eng-lead), and a real Telegram notification is sent.
5. **Risk View** -- trigger a standalone pull-request risk assessment and see the deterministic score, factor breakdown, and AI rationale.

Re-POSTing the same webhook delivery demonstrates idempotency: no duplicate incident is created.

## Credentials

All three are required; the backend raises a clear error at startup if any is missing (see `app.config.Settings.validate_integration_credentials`).

| Variable | Where to get it |
|---|---|
| `GITHUB_TOKEN` | github.com/settings/personal-access-tokens/new -- fine-grained PAT scoped to the target repo: Actions (read+write), Issues (read+write), Contents (read), Pull requests (read) |
| `GITHUB_WEBHOOK_SECRET` | Any random string you choose (`openssl rand -hex 20`); must match the repo's webhook config |
| `GEMINI_API_KEY` | aistudio.google.com -> Get API key |
| `TELEGRAM_BOT_TOKEN` | Message **@BotFather** on Telegram -> `/newbot` |
| `TELEGRAM_CHAT_ID` | Message your bot once, then `GET https://api.telegram.org/bot<TOKEN>/getUpdates` and read `result[].message.chat.id` |

`GEMINI_MODEL` / `EMBEDDING_MODEL` are plain config values, not hardcoded -- check `aistudio.google.com` for current model names if the defaults in `.env.example` ever stop working (provider model names change over time). If you change `EMBEDDING_DIM`, a new Alembic migration is needed to resize the `knowledge_chunks.embedding` pgvector column.

`TELEGRAM_CHAT_ID` is also overridable per-workspace via `PATCH /api/v1/workspace/settings` (admin only) or Settings -> Notifications in the UI; the env value is just the default.

## Local development (without Docker)

**Backend:**

```bash
cd backend
uv sync
cp .env.example .env   # edit DATABASE_URL to point at a reachable Postgres+pgvector
uv run alembic upgrade head
uv run python -m app.seed.seed_data
uv run python -m app.seed.seed_knowledge
uv run uvicorn app.main:app --reload
```

**Frontend:**

```bash
cd frontend
npm install
cp .env.example .env   # set VITE_API_BASE_URL if the backend isn't on localhost:8000
npm run dev
```

**Tests** (require a real reachable Postgres with the `vector` extension available -- pgvector's column type can't be emulated by SQLite):

```bash
cd backend
uv run pytest
```

The test suite creates its schema with `create_all` and does **not** drop it afterwards, so it's safe to point `DATABASE_URL` at the same database your dev Compose stack uses; each test also runs in its own rolled-back transaction. Tests that exercise a full LangGraph run (real Gemini calls) are skipped automatically if `GEMINI_API_KEY` isn't set in the environment; the policy-engine approval tests use a small in-file test double for the GitHub connector so they don't depend on network access or a real repo.

## Project structure

```
backend/app/
  models/        SQLAlchemy models (one per data-model entity)
  schemas/        Pydantic request/response schemas + the agent structured-output contract
  routers/        FastAPI routers (one per API resource)
  connectors/     GitHub + Telegram: ABC + real implementation + factory
  llm/            Gemini chat + embeddings: ABC + real implementation + factory
  agents/         The LangGraph investigation graph (state, 8 nodes, bounded retry)
  risk_engine/    Deterministic, LLM-independent release-risk scoring
  policy/         Action allowlist + approval/execution engine
  services/       Orchestration glue connecting the above to the database
  scheduler/      APScheduler jobs (webhook retry sweep, knowledge ingestion sweep)
  seed/           Idempotent demo data + sample knowledge-base seeding
frontend/src/
  api/            Typed fetch client + per-resource endpoint functions
  auth/           JWT auth context, login page, role-gated UI helpers
  components/     Layout, chart, and common UI building blocks
  pages/          The 7 screens: Dashboard, Incidents (list/detail), Risk View, Approvals, Knowledge, Settings
```

## What's deliberately out of scope for this pass

- Real GitHub App/OAuth install flow (a pre-provisioned token is assumed)
- A secrets manager (plain env vars)
- Multiple workspaces in the UI (the data model supports it; one workspace is seeded)
- Non-GitHub connectors (GitLab, Jenkins, Sentry, etc.) -- the connector interface is designed to support them later
- Automated postmortem generation, SLO tracking, and other target-product features
- A separate queue/worker process (APScheduler runs in-process with the API)

## Known API design notes

- `POST /api/v1/pull-requests/{repository_id}/{number}/risk-assessment` includes `repository_id` in the path (not just `{number}`), since a risk assessment needs to know which repository's data to use.
- A few endpoints exist beyond the literal SRS API list because other requirements need them: `POST /auth/login`, `GET /auth/me`, `POST /incidents/{id}/feedback`, `GET /actions` (list), `GET /health`.
