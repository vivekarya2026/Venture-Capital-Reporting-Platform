# syntax=docker/dockerfile:1
# ---------------------------------------------------------------------------
# Stage 1 — build the React/Vite operator SPA (served by FastAPI at /app)
# ---------------------------------------------------------------------------
FROM node:20-bookworm-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build          # → /web/dist (vite base = /app/)

# ---------------------------------------------------------------------------
# Stage 2 — Python runtime with WeasyPrint's native libs (Pango/Cairo)
# ---------------------------------------------------------------------------
FROM python:3.11-slim-bookworm AS runtime

# WeasyPrint 69 renders text via Pango and rasterizes via Pillow; on Linux these
# shared libs are found by ldconfig (no DYLD dance needed, unlike macOS).
RUN apt-get update && apt-get install -y --no-install-recommends \
        libpango-1.0-0 \
        libpangocairo-1.0-0 \
        libpangoft2-1.0-0 \
        libharfbuzz0b \
        libcairo2 \
        libfontconfig1 \
        libffi8 \
        shared-mime-info \
        fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install Python deps first for layer caching.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# App code + the SPA build from stage 1.
COPY engine/ ./engine/
COPY portal/ ./portal/
COPY generate.py ./
COPY --from=web /web/dist ./web/dist

# Output dir (PDFs / uploads / batch runs). Ephemeral on hosts without a disk;
# the SQLite DB likewise resets on restart — fine for a stateless demo deploy.
ENV OUTPUT_DIR=/app/output
RUN mkdir -p /app/output

# Hosts (Render/Railway/Fly) inject $PORT; default to 8000 for local `docker run`.
ENV PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "uvicorn portal.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
