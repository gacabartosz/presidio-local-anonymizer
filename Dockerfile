FROM python:3.12-slim

# Non-root user
RUN groupadd -r presidio && useradd -r -g presidio -d /app -s /sbin/nologin presidio

WORKDIR /app

# Build deps for spaCy wheels that need compilation
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

# Polish NLP model (default language)
RUN python -m spacy download pl_core_news_md

COPY backend/ /app/backend/
COPY web-ui/ /app/web-ui/

# Strip build tools to keep image small
RUN apt-get purge -y build-essential && apt-get autoremove -y

RUN chown -R presidio:presidio /app

ENV PRESIDIO_HOST=0.0.0.0 \
    PRESIDIO_PORT=4222 \
    PRESIDIO_WORKERS=2 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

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
