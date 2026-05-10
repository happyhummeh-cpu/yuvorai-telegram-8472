"""
Yuvorai — Referral Handler
BUG FIXED:
  1. Referral count query now uses select(func.count(Referral.id)) — was missing table reference
  2. grant_referral_reward is now called from onboarding after referral saved
  3. handle_referral_callback now handles ref_view callback properly
"""

from __future__ import annotations

from datetime import datetime, timedelta

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from sqlalchemy import select, func

from config import settings
from database.db import get_session
from database.models import User, Referral, PremiumPlan
from services.analytics import track_event
from utils.helpers import require_onboarding


@require_onboarding
async def cmd_referral(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    tg_id = update.effective_user.id
    await track_event(tg_id, "cmd_referral")

    async with get_session() as session:
        user_res = await session.execute(select(User).where(User.telegram_id == tg_id))
        user: User = user_res.scalar_one_or_none()

        # BUG FIX: was select(func.count()) — no table ref, always returns 0
        ref_res = await session.execute(
            select(func.count(Referral.id)).where(
                Referral.referrer_id    == user.id,
                Referral.reward_granted == True,
            )
        )
        total_referrals = ref_res.scalar() or 0

    bot_username   = (await ctx.bot.get_me()).username
    referral_link  = f"https://t.me/{bot_username}?start=ref_{user.referral_code}"
    reward_days    = total_referrals * settings.REFERRAL_REWARD_DAYS

    # Milestone rewards text
    next_milestone = ""
    if total_referrals < 5:
        needed = 5 - total_referrals
        next_milestone = f"\n🎯 Refer *{needed} more* to unlock 1 month Growth free!"
    elif total_referrals < 10:
        needed = 10 - total_referrals
        next_milestone = f"\n🎯 Refer *{needed} more* to unlock 30 days Elite!"

    text = (
        f"🎁 *Referral Program*\n\n"
        f"Invite friends to Yuvorai and *earn free premium days!*\n\n"
        f"🔗 *Your referral link:*\n`{referral_link}`\n\n"
        f"📊 *Your Stats:*\n"
        f"• Total successful referrals: *{total_referrals}*\n"
        f"• Total reward days earned: *{reward_days} days*\n"
        f"{next_milestone}\n\n"
        f"🏆 *Reward Milestones:*\n"
        f"• 1 referral → {settings.REFERRAL_REWARD_DAYS} free Growth days\n"
        f"• 5 referrals → 1 month Growth free\n"
        f"• 10 referrals → 30 days Elite access\n\n"
        f"_Share with your college friends! 🚀_"
    )

    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("📤 Share Link", switch_inline_query=referral_link)],
        [InlineKeyboardButton("📊 My Referral Stats", callback_data="ref_stats")],
    ])
    await update.message.reply_text(text, parse_mode="Markdown", reply_markup=kb)


async def handle_referral_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """BUG FIX: was empty — now handles ref_view and ref_stats."""
    query = update.callback_query
    await query.answer()
    tg_id = update.effective_user.id
    data  = query.data

    if data in ("ref_view", "ref_stats"):
        async with get_session() as session:
            user_res = await session.execute(select(User).where(User.telegram_id == tg_id))
            user: User = user_res.scalar_one_or_none()
            if not user:
                return

            all_refs_res = await session.execute(
                select(func.count(Referral.id)).where(Referral.referrer_id == user.id)
            )
            total = all_refs_res.scalar() or 0

            rewarded_res = await session.execute(
                select(func.count(Referral.id)).where(
                    Referral.referrer_id    == user.id,
                    Referral.reward_granted == True,
                )
            )
            rewarded = rewarded_res.scalar() or 0
            pending  = total - rewarded

        bot_username  = (await ctx.bot.get_me()).username
        referral_link = f"https://t.me/{bot_username}?start=ref_{user.referral_code}"

        await query.message.reply_text(
            f"📊 *Your Referral Stats*\n\n"
            f"🔗 Link: `{referral_link}`\n\n"
            f"• Total referrals: *{total}*\n"
            f"• Rewards granted: *{rewarded}*\n"
            f"• Pending (friend not completed setup): *{pending}*\n\n"
            f"Reward days earned: *{rewarded * settings.REFERRAL_REWARD_DAYS} days* 🎁",
            parse_mode="Markdown",
        )


async def grant_referral_reward(session, referrer_telegram_id: int) -> None:
    """
    Called from onboarding with the SAME open session — no nested get_session().
    Grants Growth plan days to the referrer and marks referral as rewarded.
    """
    user_res = await session.execute(
        select(User).where(User.telegram_id == referrer_telegram_id)
    )
    referrer: User = user_res.scalar_one_or_none()
    if not referrer:
        return

    now            = datetime.utcnow()
    current_expiry = referrer.premium_expires_at or now
    new_expiry     = max(current_expiry, now) + timedelta(days=settings.REFERRAL_REWARD_DAYS)

    referrer.premium_expires_at = new_expiry
    if referrer.premium_plan == PremiumPlan.FREE:
        referrer.premium_plan = PremiumPlan.GROWTH

    # Mark pending referral as rewarded
    ref_res = await session.execute(
        select(Referral).where(
            Referral.referrer_id    == referrer.id,
            Referral.reward_granted == False,
        )
    )
    pending = ref_res.scalars().first()
    if pending:
        pending.reward_granted = True
