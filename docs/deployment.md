# Deployment

This page describes how to deploy Kensa yourself. Kensa has **no authentication**: deploy it on a private network, behind an authenticating
reverse proxy (e.g. OAuth2 Proxy, Cloudflare Access, an internal VPN), or locally only.

## Public demo (single container)

The root [`Dockerfile`](../Dockerfile) builds one image for a public, read-mostly demo: the dashboard is
statically exported (`KENSA_STATIC_EXPORT=1`) and served by the API itself (`KENSA_STATIC_DIR`), so the browser
calls `/api` on the same origin and no CORS or build-time API URL is needed. On start-up the container loads the
committed runs from `docs/results/*/results.json` with `python -m kensa.cli import-run`, so visitors see the same
stored numbers as the repository. Storage is an ephemeral SQLite file, reset on every restart.

```bash
docker build -t kensa-demo .
docker run -p 8000:8000 kensa-demo      # http://localhost:8000
```

[`render.yaml`](../render.yaml) deploys this image on Render's free plan (New → Blueprint → pick the repo).
The free instance sleeps when idle, so the first request after a pause takes a little while. The blueprint sets
`KENSA_ALLOW_DELETE=false` (visitors cannot delete the stored runs), `KENSA_MAX_EXTERNAL_CALLS_PER_RUN=0` and no LLM
key: the hosted demo never calls a paid provider. Visitors can still run new offline evaluations.

## Components

| Component | Runtime | Default port | Image |
|---|---|---|---|
| Backend API | Python 3.11+ / Uvicorn | 8000 | `backend/Dockerfile` |
| Dashboard | Node.js 20+ (Next.js standalone server) | 3000 | `frontend/Dockerfile` |
| Database | SQLite file, or PostgreSQL 15+ with the `vector` extension | 5432 | `pgvector/pgvector:pg16` |

## Environment variables

All variables are listed with placeholders in [`.env.example`](../.env.example). The important ones:

| Variable | Purpose |
|---|---|
| `KENSA_DATABASE_URL` | `sqlite:///./data/kensa.db` (default) or `postgresql+psycopg://USER:PASSWORD@HOST:5432/DB` |
| `KENSA_VECTOR_STORE` | `memory` (default) or `pgvector` (requires PostgreSQL) |
| `KENSA_CORS_ORIGINS` | Comma-separated origins allowed to call the API, i.e. the dashboard URL |
| `KENSA_STATIC_DIR` | Serve a statically exported dashboard from the API at `/` (single-container demo) |
| `KENSA_ALLOW_DELETE` | `true` (default); `false` makes run/dataset deletion return 403 |
| `KENSA_ENVIRONMENT` | `development` (default), `production` or `test` (`test` skips logging setup) |
| `KENSA_MAX_*` | Upload size, questions/pipelines per run, concurrent runs, external calls per run |
| `KENSA_LLM_*`, `KENSA_EMBEDDING_*` | Optional providers; keys go in your secret store, never in the image |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` | Optional tracing |
| `NEXT_PUBLIC_KENSA_API_URL` | **Build-time** for the dashboard: the API URL as seen from the user's browser |

## Database setup

PostgreSQL with pgvector:

```sql
CREATE USER kensa WITH PASSWORD 'change-me';
CREATE DATABASE kensa OWNER kensa;
\c kensa
CREATE EXTENSION IF NOT EXISTS vector;   -- needs superuser once, or a managed service that allows it
```

Then create the tables (also done automatically on API startup):

```bash
KENSA_DATABASE_URL=postgresql+psycopg://kensa:change-me@db-host:5432/kensa python -m kensa.cli init-db
```

**Migrations:** the MVP uses SQLAlchemy `create_all` (creates missing tables, never alters existing ones).
There is no migration framework yet; before changing models in a deployed instance, add Alembic.
Back up the database before upgrading Kensa.

## Build commands

```bash
# Backend
cd backend && pip install .            # add ".[llm]" / ".[observability]" if needed
uvicorn kensa.api.main:app --host 0.0.0.0 --port 8000

# Dashboard
cd frontend && npm ci
NEXT_PUBLIC_KENSA_API_URL=https://kensa-api.example.internal npm run build
node .next/standalone/server.js        # copy .next/static and public next to it, as the Dockerfile does

# Containers
docker build -t kensa-backend ./backend
docker build -t kensa-frontend --build-arg NEXT_PUBLIC_KENSA_API_URL=https://kensa-api.example.internal ./frontend
docker compose up --build              # local stack with PostgreSQL + pgvector
```

## Health checks

- `GET /api/health` returns `200` with `{"status": "ok" | "degraded", "database_ok": bool, ...}`.
  Use it for liveness; alert on `database_ok == false` for readiness. The backend image has a Docker
  `HEALTHCHECK` on this endpoint.
- The dashboard serves `/` with `200` when the Next.js server is up.

## Operational notes

- **One API process.** Evaluation runs execute as in-process background tasks with a global limit
  (`KENSA_MAX_CONCURRENT_RUNS`). Run a single Uvicorn worker; multiple workers or replicas would each
  enforce their own limit. Runs interrupted by a restart are marked `failed` at startup.
- **Logs** are JSON lines on stdout. Prompt and answer text are not logged unless `KENSA_LOG_PROMPTS=true`;
  API keys are never logged.
- **Uploads** are limited by `KENSA_MAX_UPLOAD_BYTES` and only `.json` / `.jsonl` are accepted; also set a
  body-size limit on your reverse proxy.
- **External providers**: a run sends data to an LLM provider only if that provider is configured *and* the
  run opts in. Review your provider's data policy before enabling it for real documents.
- **SQLite** is fine for a single user; use PostgreSQL for anything shared.

## Example targets

Any container platform works (e.g. Cloud Run, ECS/Fargate, Fly.io, Render, Kubernetes) for the two images,
with a managed PostgreSQL that supports pgvector (e.g. Cloud SQL, RDS, Neon, Supabase). Mind the single-worker
note above: set max instances to 1 for the backend until a job queue exists.

## Known deployment limitations

- No authentication, authorization or multi-tenancy.
- No migration framework; no job queue; no rate limiting beyond the per-run safeguards.
- `NEXT_PUBLIC_KENSA_API_URL` is baked in at build time; rebuild the dashboard image to change it.
