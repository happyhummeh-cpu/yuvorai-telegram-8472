"""
Yuvorai — Opportunities Handler
Fetches, ranks, and presents personalized opportunities.
"""

from __future__ import annotations

import logging
from datetime import date

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from sqlalchemy import select, and_

from database.db import get_session
from database.models import Opportunity, User, Application, PremiumPlan
from services.ai_engine import rank_opportunities_for_user
from services.analytics import track_event
from utils.helpers import (
    require_onboarding, check_premium, escape_md,
    OPPORTUNITY_TYPE_EMOJI, format_deadline,
)

logger = logging.getLogger(__name__)

FREE_LIMIT = 3  # opportunities shown to free users


# ─────────────────────────────────────────────────────────────────────────────
# /opportunities command
# ─────────────────────────────────────────────────────────────────────────────

@require_onboarding
async def cmd_opportunities(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    tg_id = update.effective_user.id
    await track_event(tg_id, "cmd_opportunities")

    async with get_session() as session:
        user_result = await session.execute(select(User).where(User.telegram_id == tg_id))
        user: User = user_result.scalar_one_or_none()

        # Fetch active, verified, non-expired opportunities
        today = date.today()
        opp_result = await session.execute(
            select(Opportunity).where(
                and_(
                    Opportunity.is_active == True,
                    Opportunity.is_verified == True,
                )
            ).order_by(Opportunity.created_at.desc()).limit(50)
        )
        all_opps = opp_result.scalars().all()

    if not all_opps:
        await update.message.reply_text(
            "🔍 No opportunities available right now\\. Check back soon — we update daily\\!",
            parse_mode="MarkdownV2",
        )
        return

    # AI ranking
    loading_msg = await update.message.reply_text("🤖 Finding the best matches for you…")
    ranked = await rank_opportunities_for_user(user, list(all_opps), top_n=20)

    # Plan-based limit
    is_premium = user.premium_plan != PremiumPlan.FREE
    display = ranked if is_premium else ranked[:FREE_LIMIT]

    await loading_msg.delete()
    await _send_opportunity_feed(update, user, display, total_found=len(ranked), is_premium=is_premium)


async def _send_opportunity_feed(
    update: Update,
    user: User,
    opportunities: list[Opportunity],
    total_found: int,
    is_premium: bool,
) -> None:
    header = (
        f"🎯 *{len(opportunities)} Personalised Opportunities for You*\n"
        f"_Ranked by AI based on your profile_\n"
        + ("" if is_premium else f"\n⚡ _Upgrade to see all {total_found} matches_\n")
    )
    await update.message.reply_text(header, parse_mode="Markdown")

    for opp in opportunities:
        await _send_opportunity_card(update, opp)

    if not is_premium:
        kb = [[InlineKeyboardButton("💎 Unlock All Opportunities", callback_data="prem_view")]]
        await update.message.reply_text(
            f"_...and {total_found - len(opportunities)} more opportunities waiting for you._",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(kb),
        )


async def _send_opportunity_card(update: Update, opp: Opportunity) -> None:
    emoji = OPPORTUNITY_TYPE_EMOJI.get(opp.type.value, "🔗")
    badges = []
    if opp.is_beginner_friendly:
        badges.append("🟢 Beginner Friendly")
    if opp.is_low_competition:
        badges.append("🎯 Low Competition")
    if opp.is_verified:
        badges.append("✅ Verified")
    badge_line = "  ".join(badges)

    deadline_str = format_deadline(opp.deadline)
    eligibility  = f"\n👤 *Eligibility:* {opp.eligibility}" if opp.eligibility else ""

    text = (
        f"{emoji} *{escape_md(opp.title)}*\n"
        f"{badge_line}\n\n"
        f"{escape_md(opp.summary)}\n"
        f"{eligibility}\n"
        f"⏰ *Deadline:* {deadline_str}\n"
        f"📊 *Difficulty:* {opp.difficulty.value.capitalize()}"
    )

    kb = InlineKeyboardMarkup([[
        InlineKeyboardButton("🚀 Apply Now", url=opp.apply_link),
        InlineKeyboardButton("📌 Save",      callback_data=f"opp_save_{opp.id}"),
    ]])

    try:
        await update.message.reply_text(text, parse_mode="Markdown", reply_markup=kb)
    except Exception as e:
        logger.warning(f"Card send error for opp {opp.id}: {e}")


# ─────────────────────────────────────────────────────────────────────────────
# Callback: opp_save_<id>
# ─────────────────────────────────────────────────────────────────────────────

async def handle_opportunity_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    tg_id = update.effective_user.id
    data   = query.data  # "opp_save_<id>"

    if data.startswith("opp_save_"):
        opp_id = int(data.split("_")[-1])
        async with get_session() as session:
            user_result = await session.execute(select(User).where(User.telegram_id == tg_id))
            user = user_result.scalar_one_or_none()
            if user:
                existing = await session.execute(
                    select(Application).where(
                        and_(Application.user_id == user.id, Application.opportunity_id == opp_id)
                    )
                )
                if not existing.scalar_one_or_none():
                    session.add(Application(user_id=user.id, opportunity_id=opp_id))
                    await query.answer("📌 Saved to your list!", show_alert=True)
                    await track_event(tg_id, "opp_saved", {"opp_id": opp_id})
                else:
                    await query.answer("Already saved!", show_alert=True)
