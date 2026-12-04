# Single-stage image for the PISTA FastAPI backend

FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000

WORKDIR /app

# Install system dependencies for C-extensions, LightGBM, and PostgreSQL client
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libgomp1 \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy backend application code and ML champion artifacts
COPY app/ ./app/
COPY artifacts/ ./artifacts/

# Run as an unprivileged user; /data holds the SQLite file when no DATABASE_URL is set
RUN useradd --create-home --uid 10001 pista && mkdir -p /data && chown -R pista /app /data
USER pista

# Health check
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

EXPOSE 8000

# Start production server (respects PORT passed by Google Cloud Run or defaults to 8000)
CMD ["sh", "-c", "python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
