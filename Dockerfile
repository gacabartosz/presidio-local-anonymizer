# =============================================================================
# Presidio Local Anonymizer - Docker Build
# =============================================================================
FROM python:3.12-slim

# Create non-root user
RUN groupadd -r presidio && useradd -r -g presidio -d /app -s /sbin/nologin presidio

WORKDIR /app

# Install system deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy project files
COPY pyproject.toml VERSION ./
COPY backend/ ./backend/

# Install Python dependencies
RUN pip install --no-cache-dir . && \
    pip install --no-cache-dir gunicorn structlog langdetect

# Download SpaCy models
RUN python -m spacy download pl_core_news_md && \
    python -m spacy download en_core_web_lg

# Remove build tools to reduce image size
RUN apt-get purge -y build-essential && apt-get autoremove -y && rm -rf /var/lib/apt/lists/*

# Copy web UI
COPY web-ui/ ./web-ui/

# Create directories for volumes
RUN mkdir -p /app/config /app/plugins /app/logs \
    && chown -R presidio:presidio /app

# Copy default config
COPY backend/config/ /app/config/

# Environment variables
ENV PRESIDIO_HOST=0.0.0.0 \
    PRESIDIO_PORT=4222 \
    PRESIDIO_WORKERS=2 \
    PRESIDIO_LOG_LEVEL=INFO \
    PRESIDIO_LANGUAGES=pl,en \
    PRESIDIO_CONFIG_DIR=/app/config \
    PRESIDIO_PLUGINS_DIR=/app/plugins \
    PYTHONPATH=/app \
    PYTHONUNBUFFERED=1

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=90s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:4222/api/health')" || exit 1

EXPOSE 4222

USER presidio

CMD ["gunicorn", \
     "--bind", "0.0.0.0:4222", \
     "--workers", "2", \
     "--worker-class", "gthread", \
     "--threads", "4", \
     "--timeout", "120", \
     "--access-logfile", "-", \
     "--error-logfile", "-", \
     "--chdir", "/app/backend", \
     "wsgi:app"]
