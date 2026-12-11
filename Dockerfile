# Build frontend PWA
FROM node:24-alpine AS frontend-builder
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Image Python backend
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_SYSTEM_PYTHON=1

RUN pip install --no-cache-dir uv

WORKDIR /app/backend
COPY README.md /app/README.md
COPY backend/pyproject.toml backend/alembic.ini ./
COPY backend/alembic ./alembic
COPY backend/src ./src
RUN uv pip install --no-cache .

COPY --from=frontend-builder /frontend/dist /app/frontend/dist

EXPOSE 8000
CMD ["uvicorn", "ma_gouvernante.main:app", "--host", "0.0.0.0", "--port", "8000"]
