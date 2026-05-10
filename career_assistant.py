"""
Yuvorai — Career Assistant Chat Handler
BUG 5 FIX: Chat sessions auto-expire after 2h idle (memory leak prevention)
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from sqlalchemy import select

from config import settings
from database.db import get_session
from database.models import User, PremiumPlan
from services.ai_engine import career_chat
from services.analytics import track_event
from utils.helpers import require_onboarding

logger = logging.getLogger(__name__)

# BUG 5 FIX: Store (history, last_active) tuple — auto-cleanup idle sessions
_chat_sessions: dict[int, dict] = {}
_SESSION_TTL = timedelta(hours=2)


def _get_history(tg_id: int) -> list:
    now = datetime.utcnow()
    # Cleanup expired sessions
    expired = [k for k, v in _chat_sessions.items()
               if now - v["last_active"] > _SESSION_TTL]
    for k in expired:
        _chat_sessions.pop(k, None)

    if tg_id not in _chat_sessions:
        _chat_sessions[tg_id] = {"history": [], "last_active": now}
    _chat_sessions[tg_id]["last_active"] = now
    return _chat_sessions[tg_id]["history"]


def _set_history(tg_id: int, history: list) -> None:
    if tg_id in _chat_sessions:
        _chat_sessions[tg_id]["history"] = history[-20:]
        _chat_sessions[tg_id]["last_active"] = datetime.utcnow()


@require_onboarding
async def cmd_ask(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    tg_id = update.effective_user.id

    async with get_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == tg_id))
        user: User = result.scalar_one_or_none()

    # Reset daily counter if new day
    today = date.today()
    if user.ai_messages_reset_date != today:
        async with get_session() as session:
            result = await session.execute(select(User).where(User.telegram_id == tg_id))
            u = result.scalar_one_or_none()
            if u:
                u.daily_ai_messages = 0
                u.ai_messages_reset_date = today
                u.ai_chat_active = True
    else:
        async with get_session() as session:
            result = await session.execute(select(User).where(User.telegram_id == tg_id))
            u = result.scalar_one_or_none()
            if u:
                u.ai_chat_active = True

    if user.premium_plan == PremiumPlan.FREE and (user.daily_ai_messages or 0) >= settings.MAX_FREE_AI_MESSAGES:
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("💎 Upgrade for Unlimited Chat", callback_data="prem_view")
        ]])
        await update.message.reply_text(
            f"⚠️ You've used your *{settings.MAX_FREE_AI_MESSAGES} free AI messages* for today.\n\n"
            "Upgrade to *Growth* or *Elite* for unlimited career guidance! 🚀",
            parse_mode="Markdown",
            reply_markup=kb,
        )
        return

    # If user typed question directly: /ask <question>
    initial_text = " ".join(ctx.args) if ctx.args else None
    if initial_text:
        await _process_message(update, ctx, user, initial_text)
    else:
        await update.message.reply_text(
            "🤖 *AI Career Assistant is ready!*\n\n"
            "Ask me anything:\n"
            "• _What should I learn next?_\n"
            "• _Best internships for beginners?_\n"
            "• _How to crack placements?_\n"
            "• _Which skill should I focus on?_\n\n"
            "Just type your question 👇\n"
            "Send /endchat when done.",
            parse_mode="Markdown",
        )
    await track_event(tg_id, "ai_chat_started")


async def handle_ai_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    tg_id = update.effective_user.id
    text  = update.message.text.strip()
    if not text:
        return

    async with get_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == tg_id))
        user: User = result.scalar_one_or_none()

    if not user or not user.ai_chat_active:
        return

    if user.premium_plan == PremiumPlan.FREE and (user.daily_ai_messages or 0) >= settings.MAX_FREE_AI_MESSAGES:
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("💎 Upgrade Now", callback_data="prem_view")
        ]])
        await update.message.reply_text(
            "⚠️ Daily free message limit reached. Upgrade for unlimited access!",
            reply_markup=kb,
        )
        # Auto end session on limit
        async with get_session() as session:
            result = await session.execute(select(User).where(User.telegram_id == tg_id))
            u = result.scalar_one_or_none()
            if u:
                u.ai_chat_active = False
        return

    await _process_message(update, ctx, user, text)


async def _process_message(
    update: Update, ctx: ContextTypes.DEFAULT_TYPE, user: User, text: str
) -> None:
    tg_id   = user.telegram_id
    history = _get_history(tg_id)

    await ctx.bot.send_chat_action(chat_id=tg_id, action="typing")
    reply = await career_chat(user, history, text)

    history.append({"role": "user",      "content": text})
    history.append({"role": "assistant", "content": reply})
    _set_history(tg_id, history)

    async with get_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == tg_id))
        u = result.scalar_one_or_none()
        if u:
            u.daily_ai_messages = (u.daily_ai_messages or 0) + 1

    await update.message.reply_text(reply, parse_mode="Markdown")
    await track_event(tg_id, "ai_message_sent")


async def cmd_end_chat(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    tg_id = update.effective_user.id
    _chat_sessions.pop(tg_id, None)

    async with get_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == tg_id))
        u = result.scalar_one_or_none()
        if u:
            u.ai_chat_active = False

    await update.message.reply_text(
        "✅ Chat session ended. Come back anytime with /ask!\n\n"
        "🎯 Use /opportunities to explore new opportunities."
    )
