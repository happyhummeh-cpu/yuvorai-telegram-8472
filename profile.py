"""
Yuvorai — Profile Handler
View and update user profile.
"""

from __future__ import annotations

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from sqlalchemy import select, func

from database.db import get_session
from database.models import User
from utils.helpers import require_onboarding


@require_onboarding
async def cmd_profile(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    tg_id = update.effective_user.id

    async with get_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == tg_id))
        user: User = result.scalar_one_or_none()

    plan_emoji = {
        "free": "🆓", "starter": "⚡", "growth": "🌱", "elite": "💎"
    }.get(user.premium_plan.value, "🆓")

    interests = ", ".join(user.interests) if user.interests else "Not set"
    goals     = ", ".join(user.goals)     if user.goals     else "Not set"

    expiry_text = ""
    if user.premium_expires_at and user.premium_plan.value != "free":
        expiry_text = f"\n⏳ Plan expires: {user.premium_expires_at.strftime('%d %b %Y')}"

    text = (
        f"👤 *Your Yuvorai Profile*\n\n"
        f"🧑 Name: *{user.name}*\n"
        f"🏫 College: *{user.college}*\n"
        f"📚 Branch: *{user.branch}*\n"
        f"📅 Year: *{user.year}*\n"
        f"⚡ Skill Level: *{user.skill_level.value.capitalize()}*\n"
        f"💡 Interests: *{interests}*\n"
        f"🎯 Goals: *{goals}*\n"
        f"{plan_emoji} Plan: *{user.premium_plan.value.capitalize()}*{expiry_text}\n"
        f"🎁 Referral Code: `{user.referral_code}`\n"
        f"📅 Joined: {user.created_at.strftime('%d %b %Y') if user.created_at else 'N/A'}"
    )

    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✏️ Edit Profile",    callback_data="profile_edit")],
        [InlineKeyboardButton("💎 Upgrade Plan",    callback_data="prem_view")],
        [InlineKeyboardButton("🎁 Referral Program",callback_data="ref_view")],
    ])

    await update.message.reply_text(text, parse_mode="Markdown", reply_markup=kb)


@require_onboarding
async def cmd_edit_profile(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "✏️ To update your profile, use /start to go through the onboarding again.\n"
        "Your existing data will be updated. 🔄"
    )
