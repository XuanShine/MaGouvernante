# ── Application web ──
FROM node:24-alpine AS web
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ── Dépendances Python, aux versions exactes de uv.lock ──
FROM python:3.12-slim AS python
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /bin/
ENV UV_PYTHON_DOWNLOADS=0 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY README.md /app/README.md
COPY backend/src ./src
RUN uv sync --frozen --no-dev --no-editable

# ── Image finale ──
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PATH=/app/backend/.venv/bin:$PATH
WORKDIR /app/backend
COPY --from=python /app/backend/.venv ./.venv
COPY backend/alembic.ini ./
COPY backend/alembic ./alembic
COPY api /app/api
COPY --from=web /frontend/dist /app/frontend/dist

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --retries=5 --start-period=20s \
    CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/v1/sante', timeout=3)"]
# Un seul processus : le direct et le frein à la connexion vivent en mémoire.
# Le conteneur n'est joignable que par son relais HTTPS, d'où la confiance dans X-Forwarded-For.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn --factory ma_gouvernante.main:creer_app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*' --timeout-graceful-shutdown 5"]
