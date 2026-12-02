# TollVision backend image.
# Build context = repository root (so the sibling `ai_module` package is included):
#   docker build -f backend/Dockerfile -t tollvision-backend .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    TZ=UTC

WORKDIR /srv/backend

# curl is used by the HEALTHCHECK
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt

COPY ai_module /srv/ai_module
COPY backend/app ./app
COPY backend/pytest.ini ./pytest.ini
COPY backend/tests ./tests

# Run as an unprivileged user.
RUN useradd -m -u 10001 tollvision && mkdir -p media generated_reports && chown -R tollvision /srv
USER tollvision

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s CMD curl -fs http://localhost:${PORT:-8000}/health || exit 1
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips=*"]
