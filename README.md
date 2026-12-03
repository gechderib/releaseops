# ReleaseOps AI

An AI-powered DevOps reliability and release-intelligence platform. This repository is the **MVP vertical-slice scaffold**: a LangGraph-orchestrated investigation pipeline, a deterministic release-risk engine, a human-approval gate for any state-changing action, pgvector-backed RAG over runbooks/resolved incidents, and a React dashboard -- all runnable with **zero external credentials** via mock adapters that stand in for GitHub, Gemini, and Telegram.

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
| LLM | Google Gemini (mockable) |
| External integrations | GitHub REST API, Telegram Bot API (both mockable) |

## Quickstart (Docker Compose, no credentials needed)

```bash
cp .env.example .env
docker compose up --build
```

This starts Postgres+pgvector, the FastAPI backend (migrations + demo-data seeding run automatically on boot), and the React frontend.

- Frontend: http://localhost:5173
- API: http://localhost:8000/api/v1 (interactive docs at http://localhost:8000/docs)

### Demo accounts

All seeded with password `demo-password-123`:

| Email | Role |
|---|---|
| `developer@releasops.demo` | Developer |
| `sre@releasops.demo` | DevOps / SRE |
| `lead@releasops.demo` | Engineering Lead |
| `admin@releasops.demo` | Administrator |

### Running the end-to-end demo

With the stack up, trigger a simulated failed GitHub Actions run:

```bash
cd backend
uv run python scripts/send_sample_webhook.py
```

This signs and POSTs a `workflow_run` failure webhook. Within a few seconds the backend will have collected (mock) evidence, run the full LangGraph investigation, computed a risk-contextualized report, and proposed at least one remediation action. Open the frontend, sign in as `sre@releasops.demo`, and you'll see:

1. **Dashboard** -- the new incident, failure-category breakdown, MTTA/MTTR tiles.
2. **Incidents -> incident detail** -- summary, probable causes with confidence, evidence excerpts, related commits, retrieved knowledge (with relevance scores), uncertainty notes, and a feedback widget.
3. **Approvals** -- the proposed GitHub action(s) (e.g. `github_create_issue`), with full parameters, awaiting your approval.
4. Approve one -- the mock GitHub connector "executes" it, an audit event is recorded (visible under Settings -> Audit Log as an admin/eng-lead), and a Telegram notification is logged (visible in `docker compose logs backend`, since Telegram is mocked by default).
5. **Risk View** -- trigger a standalone pull-request risk assessment and see the deterministic score, factor breakdown, and AI rationale.

Re-running the same `--run-id` (or re-POSTing the same webhook delivery) demonstrates idempotency: no duplicate incident is created.

## Mock vs. real integrations

Every external call (GitHub, Gemini, Telegram) goes through an interface with a mock and a real implementation, selected by env flags -- no code changes are needed to go from the demo to real credentials.

```bash
# .env
MOCK_INTEGRATIONS=false      # or leave true and flip only one service below
# MOCK_GITHUB=false
# MOCK_LLM=false
# MOCK_TELEGRAM=false

GITHUB_TOKEN=ghp_...
GITHUB_WEBHOOK_SECRET=<a real secret shared with your GitHub webhook config>
GEMINI_API_KEY=...
TELEGRAM_BOT_TOKEN=...
TELEGRAM_CHAT_ID=...
```

The backend fails fast at startup (not silently) if a service is set to real mode without its credential present. Mock mode isn't a static fixture: the mock GitHub connector generates deterministic-but-varied failure scenarios (seeded by repo+run id), the mock Gemini client runs real rule-based heuristics over that mocked evidence, and the mock embedding client uses a bag-of-tokens hash so RAG similarity search behaves sensibly without any external embedding API.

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

The test suite creates its schema with `create_all` and does **not** drop it afterwards, so it's safe to point `DATABASE_URL` at the same database your dev Compose stack uses; each test also runs in its own rolled-back transaction.

## Project structure

```
backend/app/
  models/        SQLAlchemy models (one per data-model entity)
  schemas/        Pydantic request/response schemas + the agent structured-output contract
  routers/        FastAPI routers (one per API resource)
  connectors/     GitHub + Telegram: ABC + mock + real + factory (the mock/real swap boundary)
  llm/            Gemini chat + embeddings: ABC + mock + real + factory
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
