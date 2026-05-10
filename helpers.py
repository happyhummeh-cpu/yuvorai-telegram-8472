"""
Yuvorai — Helper Utilities
Shared constants, keyboard builders, decorators, and formatters.
"""

from __future__ import annotations

import functools
import re
from datetime import date
from typing import Optional

from telegram import Update, InlineKeyboardButton
from telegram.ext import ContextTypes
from sqlalchemy import select

# ─────────────────────────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────────────────────────

INTERESTS_OPTIONS = [
    "AI / ML", "Web Dev", "App Dev", "Cybersecurity",
    "DSA", "Design", "Startups", "Placements",
    "Blockchain", "Cloud", "Data Science", "Game Dev",
]

GOALS_OPTIONS = [
    "Internships", "Placements", "Freelancing",
    "Open Source", "Startup Building", "Hackathons",
    "Research", "Higher Studies",
]

YEAR_OPTIONS = [
    ("1st Year", "1"),
    ("2nd Year", "2"),
    ("3rd Year", "3"),
    ("4th Year", "4"),
    ("5th Year / PG", "5"),
]

SKILL_OPTIONS = [
    ("🌱 Beginner",     "beginner"),
    ("⚡ Intermediate", "intermediate"),
    ("🔥 Advanced",     "advanced"),
]

OPPORTUNITY_TYPE_EMOJI = {
    "internship":  "💼",
    "hackathon":   "🏆",
    "contest":     "🏅",
    "scholarship": "🎓",
    "open_source": "🌍",
    "startup":     "🚀",
    "placement":   "🏢",
    "other":       "🔗",
}

# ─────────────────────────────────────────────────────────────────────────────
# Keyboard builders
# ─────────────────────────────────────────────────────────────────────────────

def build_multi_select_keyboard(
    options: list,
    prefix: str,
    selected: Optional[list] = None,
    single: bool = False,
    columns: int = 2,
) -> list[list[InlineKeyboardButton]]:
    if selected is None:
        selected = []
    rows: list[list[InlineKeyboardButton]] = []
    row:  list[InlineKeyboardButton]       = []
    for opt in options:
        label, value = opt if isinstance(opt, tuple) else (opt, opt)
        is_sel  = (not single) and (value in selected)
        display = f"✅ {label}" if is_sel else label
        row.append(InlineKeyboardButton(display, callback_data=f"{prefix}_{value}"))
        if len(row) == columns:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return rows


# BUG 1 FIX: parse_multi_select was imported in onboarding but never defined
def parse_multi_select(selected_keys: list, options: list) -> list[str]:
    """Return display labels for selected option keys."""
    mapping = {}
    for opt in options:
        if isinstance(opt, tuple):
            label, value = opt
        else:
            label = value = opt
        mapping[value] = label
    return [mapping[k] for k in selected_keys if k in mapping]


# ─────────────────────────────────────────────────────────────────────────────
# Decorators
# ─────────────────────────────────────────────────────────────────────────────

def require_onboarding(func):
    """Redirect to /start if user hasn't completed onboarding."""
    @functools.wraps(func)
    async def wrapper(update: Update, ctx: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        from database.db import get_session
        from database.models import User
        tg_id = update.effective_user.id
        async with get_session() as session:
            result = await session.execute(select(User).where(User.telegram_id == tg_id))
            user = result.scalar_one_or_none()
        if not user or not user.onboarding_complete:
            await update.message.reply_text(
                "👋 Hey! Let's get you set up first.\n\n"
                "Send /start to begin your Yuvorai journey! 🚀"
            )
            return
        return await func(update, ctx, *args, **kwargs)
    return wrapper


def check_premium(user, min_plan: str = "starter") -> bool:
    plan_order = {"free": 0, "starter": 1, "growth": 2, "elite": 3}
    return plan_order.get(user.premium_plan.value, 0) >= plan_order.get(min_plan, 1)


# ─────────────────────────────────────────────────────────────────────────────
# Text formatters
# ─────────────────────────────────────────────────────────────────────────────

# BUG 2 FIX: safe_md escapes ALL MarkdownV2 special characters in user-supplied strings
def safe_md(text: str) -> str:
    """Escape all MarkdownV2 special characters in user-supplied text."""
    special = r"\_*[]()~`>#+-=|{}.!"
    return re.sub(f"([{re.escape(special)}])", r"\\\1", str(text))


def escape_md(text: str) -> str:
    """Escape Telegram Markdown v1 special characters (for parse_mode='Markdown')."""
    return re.sub(r"([_*`\[])", r"\\\1", str(text))


def format_deadline(deadline: Optional[date]) -> str:
    if not deadline:
        return "Open / Rolling"
    delta = (deadline - date.today()).days
    if delta < 0:
        return f"🔴 Expired ({deadline.strftime('%d %b %Y')})"
    if delta == 0:
        return "🔴 TODAY — Apply now!"
    if delta <= 3:
        return f"🔴 {deadline.strftime('%d %b %Y')} ({delta}d left!)"
    if delta <= 7:
        return f"🟡 {deadline.strftime('%d %b %Y')} ({delta} days left)"
    return f"🟢 {deadline.strftime('%d %b %Y')} ({delta} days left)"


def truncate(text: str, max_len: int = 200) -> str:
    if len(text) <= max_len:
        return text
    return text[:max_len].rstrip() + "…"
