# ── Yuvorai — Procfile ────────────────────────────────────────────────────────
# Used by Railway, Render, and Heroku for deployment.
#
# Choose ONE of these based on what you're deploying:

# Option 1: Telegram Bot only
telegram: python main.py

# Option 2: WhatsApp Webhook only
whatsapp: uvicorn run_whatsapp:app --host 0.0.0.0 --port $PORT

# Option 3: Both together (recommended for production)
web: python run_all.py
