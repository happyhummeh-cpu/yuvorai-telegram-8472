"""
Yuvorai — Premium Handler
Displays plan comparison and handles upgrade flow.
BUG FIXED: prem_view callback now sends new message instead of calling cmd_premium
            (update.message is None inside a callback context)
"""

from __future__ import annotations

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from sqlalchemy import select

from database.db import get_session
from database.models import User, PremiumPlan
from services.analytics import track_event
from utils.helpers import require_onboarding
from config import settings


PLAN_FEATURES = {
    PremiumPlan.FREE: {
        "emoji": "🆓", "label": "Free", "price": "₹0",
        "features": [
            "3 opportunity alerts/day",
            "5 AI messages/day",
            "Basic pods access",
        ],
    },
    PremiumPlan.STARTER: {
        "emoji": "⚡", "label": "Starter", "price": f"₹{settings.PRICE_STARTER}/month",
        "features": [
            "Daily full opportunity feed",
            "10 AI messages/day",
            "All free pods",
            "Networking tips",
        ],
    },
    PremiumPlan.GROWTH: {
        "emoji": "🌱", "label": "Growth", "price": f"₹{settings.PRICE_GROWTH}/month",
        "features": [
            "Personalised AI recommendations",
            "Unlimited AI messages",
            "All pods (DSA, Startup, Open Source)",
            "AI networking templates",
            "Deadline reminders",
        ],
    },
    PremiumPlan.ELITE: {
        "emoji": "💎", "label": "Elite", "price": f"₹{settings.PRICE_ELITE}/month",
        "features": [
            "Everything in Growth",
            "AI career roadmaps",
            "Resume review",
            "Accountability circles",
            "Exclusive Elite community",
            "Mentorship sessions",
            "Priority support",
        ],
    },
}


def _build_premium_text(current: PremiumPlan) -> str:
    text = "💎 *Yuvorai Premium Plans*\n_Invest in your career — starting at ₹5_\n\n"
    for plan, info in PLAN_FEATURES.items():
        marker = " ← *Your Plan*" if plan == current else ""
        text += (
            f"{info['emoji']} *{info['label']}* — {info['price']}{marker}\n"
            + "\n".join(f"  ✓ {f}" for f in info["features"])
            + "\n\n"
        )
    text += "_All plans help you discover better opportunities and grow faster._"
    return text


def _build_premium_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"⚡ Get Starter — ₹{settings.PRICE_STARTER}/mo", callback_data="prem_buy_starter")],
        [InlineKeyboardButton(f"🌱 Get Growth — ₹{settings.PRICE_GROWTH}/mo",  callback_data="prem_buy_growth")],
        [InlineKeyboardButton(f"💎 Get Elite — ₹{settings.PRICE_ELITE}/mo",    callback_data="prem_buy_elite")],
        [InlineKeyboardButton("🎁 Earn Free Days (Referral)",                  callback_data="prem_referral")],
    ])


@require_onboarding
async def cmd_premium(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    tg_id = update.effective_user.id
    await track_event(tg_id, "cmd_premium")

    async with get_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == tg_id))
        user: User = result.scalar_one_or_none()

    text = _build_premium_text(user.premium_plan)
    await update.message.reply_text(text, parse_mode="Markdown", reply_markup=_build_premium_keyboard())


async def handle_premium_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    tg_id = update.effective_user.id
    data  = query.data

    # BUG FIX: use query.message.reply_text instead of update.message
    # (update.message is None inside callback context)
    if data == "prem_view":
        async with get_session() as session:
            result = await session.execute(select(User).where(User.telegram_id == tg_id))
            user: User = result.scalar_one_or_none()
        text = _build_premium_text(user.premium_plan if user else PremiumPlan.FREE)
        await query.message.reply_text(text, parse_mode="Markdown", reply_markup=_build_premium_keyboard())
        return

    if data == "prem_referral":
        await query.message.reply_text(
            "🎁 Use /referral to get your unique link and earn free premium days!"
        )
        return

    plan_map = {
        "prem_buy_starter": PremiumPlan.STARTER,
        "prem_buy_growth":  PremiumPlan.GROWTH,
        "prem_buy_elite":   PremiumPlan.ELITE,
    }
    plan = plan_map.get(data)
    if not plan:
        return

    info = PLAN_FEATURES[plan]
    await query.message.reply_text(
        f"💳 *Payment for {info['emoji']} {info['label']} Plan*\n\n"
        f"Amount: *{info['price']}*\n\n"
        "To activate your plan, make payment via:\n"
        "• UPI: `yuvorai@upi`\n\n"
        "After payment, send the screenshot to @YuvoraiSupport with your plan name.\n"
        "Your account will be upgraded within 1 hour. ✅\n\n"
        "_Tip: Refer friends to earn free premium days instead!_",
        parse_mode="Markdown",
    )
    await track_event(tg_id, "premium_intent", {"plan": plan.value})
