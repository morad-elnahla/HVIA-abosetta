FROM node:24-bookworm-slim AS ui
WORKDIR /build
COPY web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY web ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 APP_ENV=production
WORKDIR /app
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock && useradd --system --create-home app
COPY server ./server
COPY migrations ./migrations
COPY alembic.ini .
COPY --from=ui /build/dist ./web/dist
USER app
EXPOSE 8000
CMD ["sh", "-c", "exec python -m uvicorn server.main:app --host 0.0.0.0 --port \"${PORT:-8000}\" --no-access-log"]
