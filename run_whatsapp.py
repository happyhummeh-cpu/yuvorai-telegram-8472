"""
Yuvorai — WhatsApp Bot Runner
Run this with: uvicorn run_whatsapp:app --host 0.0.0.0 --port 8000
For production, deploy behind nginx/caddy with HTTPS.
"""

from whatsapp.webhook import app  # noqa: F401 — FastAPI app instance
