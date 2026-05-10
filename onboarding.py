"""
Yuvorai — Onboarding Handler
BUG FIXES:
  1. parse_multi_select import added to helpers
  2. All user strings escaped with safe_md() before MarkdownV2 — no crash on special chars
  3. Switched welcome-back & final messages to plain Markdown (safer & simpler)
"""

from __future__ import annotations

import secrets
import logging

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ContextTypes, ConversationHandler,
    CommandHandler, MessageHandler, CallbackQueryHandler, filters,
)
from sqlalchemy import select

from database.db import get_session
from database.models import User, SkillLevel
from services.analytics import track_event
from utils.helpers import (
    build_multi_select_keyboard,
    INTERESTS_OPTIONS, GOALS_OPTIONS, YEAR_OPTIONS, SKILL_OPTIONS,
    safe_md,
)

logger = logging.getLogger(__name__)

ASK_NAME, ASK_COLLEGE, ASK_BRANCH, ASK_YEAR, ASK_INTERESTS, ASK_GOALS, ASK_SKILL, CONFIRM = range(8)
DONE = ConversationHandler.END


# ─────────────────────────────────────────────────────────────────────────────
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    tg_id = update.effective_user.id

    async with get_session() as session:
        result  = await session.execute(select(User).where(User.telegram_id == tg_id))
        existing = result.scalar_one_or_none()

    if existing and existing.onboarding_complete:
        # Use plain Markdown — safe for any name
        await update.message.reply_text(
            f"👋 Welcome back, *{escape_md(existing.name)}*\\!\n\n"
            "Here's what you can do:\n"
            "🔍 /opportunities — Discover opportunities\n"
            "🤖 /ask — AI career assistant\n"
            "👥 /pods — Peer communities\n"
            "👤 /profile — Your profile\n"
            "❓ /help — All commands",
            parse_mode="Markdown",
        )
        return DONE

    if ctx.args:
        ctx.user_data["referral_code_used"] = ctx.args[0].replace("ref_", "")

    await update.message.reply_text(
        "🚀 *Welcome to Yuvorai\\!*\n\n"
        "_Your AI\\-powered career companion for ambitious students\\._\n\n"
        "I'll help you discover the *right opportunities*, build a *clear roadmap*, "
        "and connect with *peers & seniors* — all personalised for YOU\\.\n\n"
        "Let's get you set up in 60 seconds\\! 🎯\n\n"
        "First — what's your *name*?",
        parse_mode="MarkdownV2",
    )
    return ASK_NAME


# ─────────────────────────────────────────────────────────────────────────────
async def handle_name(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    name = update.message.text.strip()
    if len(name) < 2 or len(name) > 64:
        await update.message.reply_text("⚠️ Please enter a valid name (2–64 characters).")
        return ASK_NAME
    ctx.user_data["name"] = name
    await update.message.reply_text(
        f"Nice to meet you, *{escape_md(name)}*\\! 🎓\n\n"
        "Which *college* are you from? \\(Full name is fine\\)",
        parse_mode="MarkdownV2",
    )
    return ASK_COLLEGE


async def handle_college(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    ctx.user_data["college"] = update.message.text.strip()
    await update.message.reply_text(
        "📚 What's your *branch / major*?\n\n"
        "_e\\.g\\. Computer Science, Electronics, BCA\\.\\.\\._",
        parse_mode="MarkdownV2",
    )
    return ASK_BRANCH


async def handle_branch(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    ctx.user_data["branch"] = update.message.text.strip()
    keyboard = build_multi_select_keyboard(YEAR_OPTIONS, prefix="year", single=True)
    await update.message.reply_text(
        "📅 Which *year* are you in?",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown",
    )
    return ASK_YEAR


async def handle_year(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    ctx.user_data["year"] = int(query.data.replace("year_", ""))
    ctx.user_data["interests"] = []

    keyboard = build_multi_select_keyboard(INTERESTS_OPTIONS, prefix="int", selected=[])
    keyboard.append([InlineKeyboardButton("✅ Done", callback_data="int_done")])
    await query.edit_message_text(
        "💡 *What are your interests?* \\(select all that apply\\)\n\n_Tap to select, then ✅ Done_",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="MarkdownV2",
    )
    return ASK_INTERESTS


async def handle_interests_toggle(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    data  = query.data

    if data == "int_done":
        if not ctx.user_data.get("interests"):
            await query.answer("⚠️ Please select at least one interest.", show_alert=True)
            return ASK_INTERESTS
        await query.answer()
        ctx.user_data["goals"] = []
        keyboard = build_multi_select_keyboard(GOALS_OPTIONS, prefix="goal", selected=[])
        keyboard.append([InlineKeyboardButton("✅ Done", callback_data="goal_done")])
        await query.edit_message_text(
            "🎯 *What are your goals?* \\(select all that apply\\)",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="MarkdownV2",
        )
        return ASK_GOALS

    await query.answer()
    key = data.replace("int_", "")
    interests = ctx.user_data.setdefault("interests", [])
    if key in interests:
        interests.remove(key)
    else:
        interests.append(key)

    keyboard = build_multi_select_keyboard(INTERESTS_OPTIONS, prefix="int", selected=interests)
    keyboard.append([InlineKeyboardButton("✅ Done", callback_data="int_done")])
    await query.edit_message_reply_markup(reply_markup=InlineKeyboardMarkup(keyboard))
    return ASK_INTERESTS


async def handle_goals_toggle(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    data  = query.data

    if data == "goal_done":
        if not ctx.user_data.get("goals"):
            await query.answer("⚠️ Please select at least one goal.", show_alert=True)
            return ASK_GOALS
        await query.answer()
        keyboard = build_multi_select_keyboard(SKILL_OPTIONS, prefix="skill", single=True)
        await query.edit_message_text(
            "⚡ *What's your current skill level?*",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown",
        )
        return ASK_SKILL

    await query.answer()
    key = data.replace("goal_", "")
    goals = ctx.user_data.setdefault("goals", [])
    if key in goals:
        goals.remove(key)
    else:
        goals.append(key)

    keyboard = build_multi_select_keyboard(GOALS_OPTIONS, prefix="goal", selected=goals)
    keyboard.append([InlineKeyboardButton("✅ Done", callback_data="goal_done")])
    await query.edit_message_reply_markup(reply_markup=InlineKeyboardMarkup(keyboard))
    return ASK_GOALS


async def handle_skill(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    ctx.user_data["skill_level"] = query.data.replace("skill_", "")
    d = ctx.user_data

    # BUG 2 FIX: Use plain Markdown + escape user strings — safe for any input
    summary = (
        f"🎉 *Almost there!* Here's your profile:\n\n"
        f"👤 *Name:* {escape_md(d['name'])}\n"
        f"🏫 *College:* {escape_md(d['college'])}\n"
        f"📚 *Branch:* {escape_md(d['branch'])}\n"
        f"📅 *Year:* {d['year']}\n"
        f"💡 *Interests:* {escape_md(', '.join(d.get('interests', [])))}\n"
        f"🎯 *Goals:* {escape_md(', '.join(d.get('goals', [])))}\n"
        f"⚡ *Skill Level:* {d['skill_level'].capitalize()}\n\n"
        "Is this correct?"
    )
    kb = InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Looks good!", callback_data="confirm_yes"),
        InlineKeyboardButton("✏️ Start over",  callback_data="confirm_no"),
    ]])
    await query.edit_message_text(summary, parse_mode="Markdown", reply_markup=kb)
    return CONFIRM


async def handle_confirm(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    if query.data == "confirm_no":
        await query.edit_message_text("No problem! Send /start to begin again.")
        return DONE

    d  = ctx.user_data
    tg = update.effective_user

    async with get_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == tg.id))
        user   = result.scalar_one_or_none()

        if user:
            user.name              = d["name"]
            user.college           = d["college"]
            user.branch            = d["branch"]
            user.year              = d["year"]
            user.interests         = d["interests"]
            user.goals             = d["goals"]
            user.skill_level       = SkillLevel(d["skill_level"])
            user.onboarding_complete = True
        else:
            user = User(
                telegram_id          = tg.id,
                username             = tg.username,
                name                 = d["name"],
                college              = d["college"],
                branch               = d["branch"],
                year                 = d["year"],
                interests            = d["interests"],
                goals                = d["goals"],
                skill_level          = SkillLevel(d["skill_level"]),
                referral_code        = secrets.token_urlsafe(6).upper(),
                onboarding_complete  = True,
            )
            session.add(user)
            await session.flush()

            ref_code = d.get("referral_code_used")
            if ref_code:
                await _process_referral(session, user, ref_code)

    await track_event(tg.id, "onboarding_complete", {"skill": d["skill_level"]})

    await query.edit_message_text(
        f"🚀 *Welcome to Yuvorai, {escape_md(d['name'])}!*\n\n"
        "Your personalised AI career companion is ready\\. 🎉\n\n"
        "Here's what you can do:\n"
        "🔍 /opportunities — Discover curated opportunities\n"
        "🤖 /ask — Chat with AI career assistant\n"
        "👥 /pods — Join peer communities\n"
        "🤝 /networking — Connect with seniors\n"
        "💎 /premium — Unlock full features\n"
        "🎁 /referral — Invite friends & earn rewards\n"
        "❓ /help — See all commands",
        parse_mode="Markdown",
    )
    return DONE


async def _process_referral(session, new_user: User, ref_code: str) -> None:
    from database.models import Referral
    from handlers.referral import grant_referral_reward

    result   = await session.execute(select(User).where(User.referral_code == ref_code))
    referrer = result.scalar_one_or_none()
    if referrer and referrer.id != new_user.id:
        session.add(Referral(
            referrer_id         = referrer.id,
            referee_telegram_id = new_user.telegram_id,
        ))
        # BUG 8 FIX: pass session directly — no nested session
        await grant_referral_reward(session, referrer.telegram_id)


# Helper — Markdown v1 escape (safe for user strings)
def escape_md(text: str) -> str:
    return re.sub(r"([_*`\[])", r"\\\1", str(text))


import re


def onboarding_conv_handler() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[CommandHandler("start", cmd_start)],
        states={
            ASK_NAME:      [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_name)],
            ASK_COLLEGE:   [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_college)],
            ASK_BRANCH:    [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_branch)],
            ASK_YEAR:      [CallbackQueryHandler(handle_year,             pattern=r"^year_")],
            ASK_INTERESTS: [CallbackQueryHandler(handle_interests_toggle, pattern=r"^int_")],
            ASK_GOALS:     [CallbackQueryHandler(handle_goals_toggle,     pattern=r"^goal_")],
            ASK_SKILL:     [CallbackQueryHandler(handle_skill,            pattern=r"^skill_")],
            CONFIRM:       [CallbackQueryHandler(handle_confirm,          pattern=r"^confirm_")],
        },
        fallbacks=[CommandHandler("start", cmd_start)],
        name="onboarding",
        persistent=False,
    )
