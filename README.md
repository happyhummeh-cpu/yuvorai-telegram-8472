# 🚀 Yuvorai — AI-Powered Career Operating System

> *The AI-powered career companion for ambitious students in India.*

Yuvorai is a fully-featured Telegram bot that helps tier-2 and tier-3 college students discover opportunities, build career clarity, connect with peers & seniors, and stay accountable — all personalised by AI.

---

## ✨ Features

| Feature | Free | Starter ₹5 | Growth ₹10 | Elite ₹49 |
|---|---|---|---|---|
| Personalized opportunity feed | 3/day | Full feed | AI-ranked | AI-ranked |
| AI career assistant | 5 msg/day | 10/day | Unlimited | Unlimited |
| Peer Pods | Basic | Basic | All pods | All pods |
| Networking templates | ❌ | ❌ | ✅ | ✅ |
| AI career roadmap | ❌ | ❌ | ❌ | ✅ |
| Resume review | ❌ | ❌ | ❌ | ✅ |
| Mentorship sessions | ❌ | ❌ | ❌ | ✅ |
| Referral program | ✅ | ✅ | ✅ | ✅ |

---

## 🗂️ Project Structure

```
yuvorai/
├── main.py                    # Bot entry point
├── config.py                  # Settings (pydantic-settings)
├── requirements.txt
├── .env.example
│
├── database/
│   ├── models.py              # SQLAlchemy ORM models
│   └── db.py                  # Async engine + session factory
│
├── handlers/
│   ├── onboarding.py          # 8-step ConversationHandler
│   ├── opportunities.py       # AI-ranked opportunity feed
│   ├── career_assistant.py    # AI chat (/ask, /endchat)
│   ├── networking.py          # Senior networking templates
│   ├── pods.py                # Peer community pods
│   ├── premium.py             # Plan display + upgrade
│   ├── referral.py            # Referral tracking + rewards
│   ├── admin.py               # Full admin panel
│   └── profile.py             # User profile view
│
├── services/
│   ├── ai_engine.py           # OpenAI: ranking, chat, templates
│   ├── alert_service.py       # Daily alert scheduler (IST)
│   └── analytics.py           # Event tracking
│
└── utils/
    └── helpers.py             # Constants, decorators, formatters
```

---

## ⚡ Quick Start

### 1. Create your Telegram Bot

1. Open Telegram → search `@BotFather`
2. Send `/newbot` → follow instructions
3. Copy your **bot token**

### 2. Get your Telegram Admin ID

1. Search `@userinfobot` on Telegram
2. Send `/start` — it shows your numeric Telegram ID

### 3. Get OpenAI API Key

1. Go to [platform.openai.com](https://platform.openai.com)
2. Create an API key

### 4. Set up the project

```bash
# Clone / download the project
cd yuvorai

# Create virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your TELEGRAM_BOT_TOKEN, OPENAI_API_KEY, ADMIN_TELEGRAM_IDS
```

### 5. Run the bot

```bash
python main.py
```

That's it! The database is created automatically on first run. 🎉

---

## 🤖 Bot Commands

| Command | Description |
|---|---|
| `/start` | Onboarding / welcome |
| `/opportunities` | AI-ranked opportunity feed |
| `/ask` | Start AI career chat |
| `/endchat` | End AI chat session |
| `/pods` | Browse & join peer communities |
| `/networking` | Get networking message templates |
| `/referral` | Your referral link & stats |
| `/premium` | View & upgrade plans |
| `/profile` | View your profile |
| `/admin` | Admin panel (admins only) |

---

## 🛠️ Admin Panel

Admins (set via `ADMIN_TELEGRAM_IDS` in `.env`) can:

- **Add Opportunities** — 6-step guided flow with AI auto-classification
- **Verify/Remove Opportunities** — Review AI-flagged and pending opportunities
- **Broadcast Messages** — Send Markdown messages to all active users
- **View Analytics** — User stats, event counts, top events
- **Manage Pods** — View membership counts

---

## 🗄️ Database

**Development:** SQLite (`yuvorai.db`) — zero setup, auto-created.

**Production:** PostgreSQL recommended.

```env
DATABASE_URL=postgresql+asyncpg://user:password@host:5432/yuvorai
```

Providers: [Railway](https://railway.app), [Render](https://render.com), [Supabase](https://supabase.com), [Neon](https://neon.tech)

---

## 🚀 Deployment

### Railway (Recommended — easiest)

```bash
# Install Railway CLI
npm install -g @railway/cli

# Login and deploy
railway login
railway init
railway up
```

Set environment variables in the Railway dashboard.

### Render

1. Push code to GitHub
2. New Web Service → connect repo
3. Build command: `pip install -r requirements.txt`
4. Start command: `python main.py`
5. Add environment variables in dashboard

### VPS (DigitalOcean/Hetzner)

```bash
# Install dependencies
pip install -r requirements.txt

# Run with systemd or screen
screen -S yuvorai
python main.py
# Ctrl+A, D to detach
```

---

## 💳 Payment Integration (Production)

The premium handler shows a UPI/manual payment flow by default.  
For automated payments, integrate **Razorpay**:

```python
# In handlers/premium.py — replace the payment message with:
import razorpay
client = razorpay.Client(auth=("KEY_ID", "KEY_SECRET"))
order = client.order.create({"amount": amount * 100, "currency": "INR"})
# Send payment link to user
```

---

## 🔧 Configuration Reference

| Variable | Default | Description |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | required | From @BotFather |
| `ADMIN_TELEGRAM_IDS` | `[]` | List of admin Telegram IDs |
| `OPENAI_API_KEY` | required | OpenAI API key |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI model |
| `DATABASE_URL` | SQLite | Database connection string |
| `DAILY_ALERT_HOUR` | `9` | Alert time (IST, 24h) |
| `MAX_FREE_OPPORTUNITIES` | `3` | Free tier daily limit |
| `MAX_FREE_AI_MESSAGES` | `5` | Free AI messages/day |
| `PRICE_STARTER` | `5` | Starter plan price (INR) |
| `PRICE_GROWTH` | `10` | Growth plan price (INR) |
| `PRICE_ELITE` | `49` | Elite plan price (INR) |
| `REFERRAL_REWARD_DAYS` | `7` | Days of premium per referral |

---

## 🔮 Roadmap

- [ ] Razorpay payment integration
- [ ] Resume upload + AI review
- [ ] AI-generated career roadmaps (visual)
- [ ] Accountability check-ins
- [ ] Senior mentor matching system
- [ ] Web dashboard (FastAPI + React)
- [ ] Behavioral analysis & fake productivity detection
- [ ] WhatsApp bot version

---

## 📄 License

MIT License — build freely, attribute kindly.

---

*Built with ❤️ for ambitious students who deserve better career infrastructure.*

---

## 📱 WhatsApp Bot Setup

Yuvorai runs on **both Telegram and WhatsApp** using the same database and AI engine.

### WhatsApp uses Meta Cloud API (Free & Official)

#### Step 1 — Create Meta Developer App
1. Go to [developers.facebook.com](https://developers.facebook.com)
2. Create a new App → Select **Business** type
3. Add **WhatsApp** product to your app
4. Go to **WhatsApp → API Setup**
5. Copy your `Phone Number ID` and `Access Token`

#### Step 2 — Configure .env
```env
WHATSAPP_ACCESS_TOKEN=your_token_here
WHATSAPP_PHONE_NUMBER_ID=your_phone_id
WHATSAPP_VERIFY_TOKEN=yuvorai_webhook_secret
```

#### Step 3 — Set Webhook URL
In Meta Dashboard → WhatsApp → Configuration:
- Webhook URL: `https://yourdomain.com/whatsapp/webhook`
- Verify Token: same as `WHATSAPP_VERIFY_TOKEN` in .env
- Subscribe to: `messages`

#### Step 4 — Run WhatsApp Server
```bash
# WhatsApp only
uvicorn run_whatsapp:app --host 0.0.0.0 --port 8000

# Both Telegram + WhatsApp together
python run_all.py
```

### WhatsApp Bot Commands (via text)
| Type this | Action |
|---|---|
| `hi` / `menu` | Show main menu |
| `opportunities` | Browse opportunities |
| `ask` | Start AI chat |
| `pods` | Browse peer communities |
| `networking` | Get networking templates |
| `profile` | View your profile |
| `premium` | See plans |
| `referral` | Get referral link |
| `endchat` | End AI session |
| `starter` / `growth` / `elite` | Upgrade plan |

### Expose Local Server for Testing (ngrok)
```bash
pip install ngrok
ngrok http 8000
# Copy the https URL → set as webhook in Meta Dashboard
```

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                     YUVORAI CORE                        │
│                                                         │
│  ┌──────────────┐    ┌────────────┐    ┌─────────────┐  │
│  │  Telegram    │    │  Shared    │    │  WhatsApp   │  │
│  │    Bot       │◄───│  Services  │───►│    Bot      │  │
│  │  (polling)   │    │            │    │  (webhook)  │  │
│  └──────────────┘    │ • Database │    └─────────────┘  │
│                      │ • AI Engine│                     │
│                      │ • Analytics│                     │
│                      │ • Alerts   │                     │
│                      └────────────┘                     │
└─────────────────────────────────────────────────────────┘
```
