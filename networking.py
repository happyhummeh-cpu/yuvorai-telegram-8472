"""
Yuvorai — Networking Handler
Helps students connect with seniors using AI-generated message templates.
BUG FIXED: Added net_back handler, removed dead callback
"""

from __future__ import annotations

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from sqlalchemy import select

from database.db import get_session
from database.models import User
from services.ai_engine import generate_networking_template
from services.analytics import track_event
from utils.helpers import require_onboarding


def _networking_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("💼 LinkedIn DM Template",  callback_data="net_linkedin")],
        [InlineKeyboardButton("🎓 Mentorship Request",    callback_data="net_mentorship")],
        [InlineKeyboardButton("📧 Cold Email Template",   callback_data="net_cold_email")],
        [InlineKeyboardButton("💡 Networking Tips",       callback_data="net_tips")],
    ])


@require_onboarding
async def cmd_networking(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    tg_id = update.effective_user.id
    await track_event(tg_id, "cmd_networking")

    await update.message.reply_text(
        "🤝 *Senior Networking System*\n\n"
        "One of the biggest career advantages is knowing the right people.\n"
        "Yuvorai gives you AI-crafted, personalised templates so your outreach stands out.\n\n"
        "Choose what you need 👇",
        parse_mode="Markdown",
        reply_markup=_networking_menu_kb(),
    )


async def handle_networking_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    tg_id = update.effective_user.id
    data  = query.data

    # BUG FIX: handle net_back — go back to main networking menu
    if data == "net_back":
        await query.message.reply_text(
            "🤝 *Senior Networking System*\n\nChoose what you need 👇",
            parse_mode="Markdown",
            reply_markup=_networking_menu_kb(),
        )
        return

    if data == "net_tips":
        await query.message.reply_text(
            "💡 *Networking Tips from Yuvorai*\n\n"
            "1️⃣ *Always personalise* — mention their specific work or post\n"
            "2️⃣ *Be clear* — say exactly why you're reaching out\n"
            "3️⃣ *Keep it short* — under 100 words for DMs\n"
            "4️⃣ *Don't ask for a job* — ask for advice or a 15-min call\n"
            "5️⃣ *Follow up once* — after 7 days, politely\n"
            "6️⃣ *Engage with their content first* — warm up the connection\n"
            "7️⃣ *Add value* — share something relevant to them\n\n"
            "🔑 _The goal of first contact is not a job — it's a conversation._",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("⬅️ Back to Templates", callback_data="net_back")
            ]]),
        )
        return

    type_map = {
        "net_linkedin":   "linkedin_dm",
        "net_mentorship": "mentorship_request",
        "net_cold_email": "cold_email",
    }

    template_type = type_map.get(data)
    if not template_type:
        return

    # Fetch user for personalisation
    async with get_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == tg_id))
        user: User = result.scalar_one_or_none()

    if not user:
        await query.message.reply_text("⚠️ Please complete setup first. Use /start")
        return

    await query.message.reply_text("✍️ Generating your personalised template…")
    template = await generate_networking_template(user, template_type)

    label_map = {
        "linkedin_dm":        "LinkedIn DM",
        "mentorship_request": "Mentorship Request",
        "cold_email":         "Cold Email",
    }

    await query.message.reply_text(
        f"📝 *Your {label_map[template_type]} Template*\n\n"
        f"```\n{template}\n```\n\n"
        "_Customise the details before sending. Good luck! 🚀_",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("🔄 Generate Another", callback_data=data),
            InlineKeyboardButton("⬅️ Back",             callback_data="net_back"),
        ]]),
    )
    await track_event(tg_id, "networking_template_generated", {"type": template_type})
