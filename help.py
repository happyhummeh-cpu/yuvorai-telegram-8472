"""
Yuvorai — Help Handler + Bot Commands Registration
Sets up /help command and registers all bot commands with Telegram.
"""

from __future__ import annotations

from telegram import Update, BotCommand, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, Application


# ── Register bot command list (shows in Telegram menu) ────────────────────────

BOT_COMMANDS = [
    BotCommand("start",         "🚀 Start Yuvorai / Onboarding"),
    BotCommand("opportunities", "🔍 Discover personalised opportunities"),
    BotCommand("ask",           "🤖 Chat with AI career assistant"),
    BotCommand("pods",          "👥 Join peer communities"),
    BotCommand("networking",    "🤝 Connect with seniors"),
    BotCommand("referral",      "🎁 Referral program & rewards"),
    BotCommand("premium",       "💎 View & upgrade plans"),
    BotCommand("profile",       "👤 View your profile"),
    BotCommand("editprofile",   "✏️ Update your profile"),
    BotCommand("endchat",       "❌ End AI chat session"),
    BotCommand("help",          "❓ Show all commands"),
]


async def set_bot_commands(app: Application) -> None:
    """Call this on startup to register commands in Telegram's menu."""
    await app.bot.set_my_commands(BOT_COMMANDS)


# ── /help command ─────────────────────────────────────────────────────────────

async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔍 Opportunities",  callback_data="help_opps"),
         InlineKeyboardButton("🤖 AI Chat",        callback_data="help_ask")],
        [InlineKeyboardButton("👥 Peer Pods",      callback_data="help_pods"),
         InlineKeyboardButton("🤝 Networking",     callback_data="help_net")],
        [InlineKeyboardButton("💎 Premium",        callback_data="help_premium"),
         InlineKeyboardButton("🎁 Referral",       callback_data="help_ref")],
    ])

    await update.message.reply_text(
        "❓ *Yuvorai — All Commands*\n\n"
        "🚀 /start — Set up or reset your profile\n"
        "🔍 /opportunities — Get AI-ranked opportunities\n"
        "🤖 /ask — Chat with your AI career assistant\n"
        "❌ /endchat — End the AI chat session\n"
        "👥 /pods — Browse & join peer communities\n"
        "🤝 /networking — AI networking templates\n"
        "💎 /premium — View plans & upgrade\n"
        "🎁 /referral — Invite friends, earn free days\n"
        "👤 /profile — View your profile & stats\n"
        "✏️ /editprofile — Update your profile\n"
        "❓ /help — Show this message\n\n"
        "💡 *Quick Tips:*\n"
        "• Use /ask to get personalised career guidance\n"
        "• Opportunities are AI-ranked just for you\n"
        "• Invite 1 friend → get 7 free Growth days 🎁\n\n"
        "_Yuvorai — Your AI Career Operating System_ 🚀",
        parse_mode="Markdown",
        reply_markup=kb,
    )


async def handle_help_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    tips = {
        "help_opps": (
            "🔍 *Opportunities*\n\n"
            "Yuvorai uses AI to rank internships, hackathons, scholarships, and more — "
            "personalised to your branch, year, interests, and skill level.\n\n"
            "• Free plan: 3 opportunities/day\n"
            "• Growth/Elite: unlimited, fully personalised\n\n"
            "Use /opportunities to see today's feed."
        ),
        "help_ask": (
            "🤖 *AI Career Assistant*\n\n"
            "Your personal AI mentor. Ask anything:\n"
            "• 'What should I learn next?'\n"
            "• 'How do I get an internship at Google?'\n"
            "• 'Review my career plan'\n"
            "• 'Which skills should I focus on?'\n\n"
            "• Free: 5 messages/day\n"
            "• Growth/Elite: unlimited\n\n"
            "Use /ask to start chatting."
        ),
        "help_pods": (
            "👥 *Peer Pods*\n\n"
            "Focused communities of students with the same goals:\n"
            "• AI Beginners 🤖\n"
            "• Placement Prep 🎯\n"
            "• DSA Grind ⚡\n"
            "• Startup Builders 🏗️\n"
            "• Hackathon Squad 🏆\n"
            "• Web Dev Hub 🌐\n"
            "• Open Source Crew 🌍\n"
            "• Elite Career Circle 💎\n\n"
            "Use /pods to join communities."
        ),
        "help_net": (
            "🤝 *Senior Networking*\n\n"
            "AI-generated, personalised templates to reach out to seniors:\n"
            "• LinkedIn DM templates\n"
            "• Mentorship request messages\n"
            "• Cold email templates\n"
            "• Proven networking tips\n\n"
            "Use /networking to get your templates."
        ),
        "help_premium": (
            "💎 *Premium Plans*\n\n"
            "• 🆓 Free — ₹0 (limited access)\n"
            "• ⭐ Starter — ₹5/month\n"
            "• 🚀 Growth — ₹10/month\n"
            "• 💎 Elite — ₹49/month\n\n"
            "Use /premium to compare plans & upgrade."
        ),
        "help_ref": (
            "🎁 *Referral Program*\n\n"
            "Invite friends and earn free premium days!\n"
            "• 1 referral = 7 free Growth days\n"
            "• 5 referrals = 1 month Growth free\n"
            "• 10 referrals = Elite access 30 days\n\n"
            "Use /referral to get your unique link."
        ),
    }

    text = tips.get(query.data, "Use /help to see all commands.")
    await query.message.reply_text(text, parse_mode="Markdown")
