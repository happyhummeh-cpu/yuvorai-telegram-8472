# ── Yuvorai — Dockerfile ──────────────────────────────────────────────────────
# Builds a production-ready container for both Telegram + WhatsApp bots.

FROM python:3.11-slim

# Metadata
LABEL maintainer="Yuvorai Team"
LABEL description="Yuvorai AI Career Bot — Telegram + WhatsApp"

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first (Docker layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy project files
COPY . .

# For persistent storage (e.g. SQLite), attach a Railway Volume to /app/data
# via the Railway dashboard. Do not use Docker VOLUME — it is not supported on Railway.

# Expose port for WhatsApp webhook server
EXPOSE 8000

# Default: run both Telegram + WhatsApp together
CMD ["python", "run_all.py"]

# ── Build & Run ───────────────────────────────────────────────────────────────
# docker build -t yuvorai .
# docker run -d --env-file .env -p 8000:8000 --name yuvorai yuvorai
#
# Telegram only:
# docker run -d --env-file .env --name yuvorai-tg yuvorai python main.py
#
# WhatsApp only:
# docker run -d --env-file .env -p 8000:8000 --name yuvorai-wa yuvorai \
#   uvicorn run_whatsapp:app --host 0.0.0.0 --port 8000
