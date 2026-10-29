# Single-container public demo: FastAPI serves the API at /api and the statically exported dashboard at /.
# Offline by default (no LLM key). At start-up it loads the committed benchmark runs from docs/results so
# visitors see real stored results immediately; the SQLite file is ephemeral and reset on every restart.
# The two-service setup (backend/Dockerfile + frontend/Dockerfile) is unchanged.

FROM node:22-alpine AS dashboard
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1 KENSA_STATIC_EXPORT=1 NEXT_PUBLIC_KENSA_API_URL=
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    KENSA_ENVIRONMENT=production KENSA_STATIC_DIR=/app/static \
    KENSA_DATABASE_URL=sqlite:////app/data/kensa.db
WORKDIR /app
COPY backend/pyproject.toml ./
COPY backend/kensa ./kensa
RUN pip install . && useradd --create-home --uid 10001 kensa && mkdir -p /app/data && chown kensa /app/data
COPY --from=dashboard /app/out ./static
COPY docs/results ./seed
USER kensa
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s \
  CMD python -c "import os,urllib.request,sys; sys.exit(0 if urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"8000\")}/api/health').status==200 else 1)"
CMD ["sh", "-c", "python -m kensa.cli import-run seed/*/results.json && exec uvicorn kensa.api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
