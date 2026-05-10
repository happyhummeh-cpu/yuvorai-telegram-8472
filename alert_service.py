"""
Yuvorai — Daily Alert Service
Sends personalised daily alerts via BOTH Telegram and WhatsApp.
Uses AI to craft motivating, non-spammy messages.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timedelta, timezone

from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select, and_

from config import settings
from database.db import get_session
from database.models import User, Opportunity, AlertLog, AlertType, PremiumPlan
from services.ai_engine import rank_opportunities_for_user, generate_daily_alert_message

logger = logging.getLogger(__name__)

IST_OFFSET        = timezone(timedelta(hours=5, minutes=30))
FREE_ALERT_LIMIT  = 1
PAID_ALERT_LIMIT  = 3


# ─────────────────────────────────────────────────────────────────────────────
# Scheduler — runs forever, fires at DAILY_ALERT_HOUR IST
# ─────────────────────────────────────────────────────────────────────────────

async def schedule_daily_alerts(bot: Bot) -> None:
    while True:
        now    = datetime.now(IST_OFFSET)
        target = now.replace(
            hour=settings.DAILY_ALERT_HOUR,
            minute=settings.DAILY_ALERT_MINUTE,
            second=0, microsecond=0,
        )
        if now >= target:
            target += timedelta(days=1)

        wait = (target - now).total_seconds()
        logger.info(f"⏰ Next alert in {wait/3600:.1f}h ({target.strftime('%H:%M IST')})")
        await asyncio.sleep(wait)

        try:
            await send_daily_alerts(bot)
        except Exception as e:
            logger.error(f"Alert run failed: {e}", exc_info=True)


# ─────────────────────────────────────────────────────────────────────────────
# Main sender
# ─────────────────────────────────────────────────────────────────────────────

async def send_daily_alerts(bot: Bot) -> None:
    logger.info("📬 Daily alert run started…")

    async with get_session() as session:
        users_res = await session.execute(
            select(User).where(
                User.is_active          == True,
                User.alerts_enabled     == True,
                User.onboarding_complete== True,
            )
        )
        users = users_res.scalars().all()

        opps_res = await session.execute(
            select(Opportunity).where(
                Opportunity.is_active   == True,
                Opportunity.is_verified == True,
            ).order_by(Opportunity.created_at.desc()).limit(100)
        )
        all_opps = opps_res.scalars().all()

    if not all_opps:
        logger.info("No opportunities to alert about.")
        return

    total_sent = 0
    for user in users:
        try:
            sent = await _alert_user(bot, user, list(all_opps))
            total_sent += sent
        except Exception as e:
            logger.warning(f"Alert failed for {user.telegram_id}: {e}")

    logger.info(f"✅ Alert run done — {total_sent} alerts to {len(users)} users.")


async def _alert_user(bot: Bot, user: User, all_opps: list[Opportunity]) -> int:
    # Already alerted IDs
    async with get_session() as session:
        done_res = await session.execute(
            select(AlertLog.reference_id).where(
                AlertLog.user_id    == user.id,
                AlertLog.alert_type == AlertType.OPPORTUNITY,
            ).order_by(AlertLog.sent_at.desc()).limit(50)
        )
        alerted_ids = {r[0] for r in done_res.all()}

    candidates = [o for o in all_opps if o.id not in alerted_ids]
    if not candidates:
        return 0

    ranked  = await rank_opportunities_for_user(user, candidates, top_n=5)
    limit   = FREE_ALERT_LIMIT if user.premium_plan == PremiumPlan.FREE else PAID_ALERT_LIMIT
    to_send = ranked[:limit]

    sent = 0
    for opp in to_send:
        # ── Telegram alert ───────────────────────────────────────────────
        success = await _send_telegram_alert(bot, user, opp)

        if success:
            async with get_session() as session:
                session.add(AlertLog(
                    user_id      = user.id,
                    alert_type   = AlertType.OPPORTUNITY,
                    reference_id = opp.id,
                ))
            sent += 1

        await asyncio.sleep(0.05)

    # Deadline warnings
    await _send_deadline_warnings(bot, user, all_opps, alerted_ids)
    return sent


async def _send_telegram_alert(bot: Bot, user: User, opp: Opportunity) -> bool:
    from utils.helpers import format_deadline
    try:
        msg = await generate_daily_alert_message(user, opp)
        text = (
            f"🔔 *Daily Opportunity Alert*\n\n"
            f"{msg}\n\n"
            f"*{opp.title}*\n"
            f"⏰ {format_deadline(opp.deadline)}\n"
            f"📊 {opp.difficulty.value.capitalize()} level"
        )
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("🚀 Apply Now",  url=opp.apply_link),
            InlineKeyboardButton("📋 More Opps", callback_data="opp_browse"),
        ]])
        await bot.send_message(
            chat_id=user.telegram_id,
            text=text,
            parse_mode="Markdown",
            reply_markup=kb,
        )
        return True
    except Exception as e:
        logger.warning(f"Telegram alert failed for {user.telegram_id}: {e}")
        return False


        msg = await generate_daily_alert_message(user, opp)
        text = (
            f"🔔 *Daily Alert from Yuvorai*\n\n"
            f"{msg}\n\n"
            f"{fmt_opportunity(opp)}\n\n"
            f"_Reply 'menu' to see all options_"
        )
        await wa_client.send_text(str(user.telegram_id), text)
    except Exception as e:
        logger.debug(f"WhatsApp alert skipped for {user.telegram_id}: {e}")


async def _send_deadline_warnings(
    bot: Bot, user: User, all_opps: list, alerted_ids: set
) -> None:
    """Warn about opportunities closing today."""
    today  = date.today()
    urgent = [
        o for o in all_opps
        if o.deadline and o.deadline == today and o.id not in alerted_ids
    ]
    for opp in urgent[:2]:
        try:
            await bot.send_message(
                chat_id=user.telegram_id,
                text=(
                    f"⏰ *Deadline TODAY!*\n\n"
                    f"*{opp.title}* closes in hours.\n"
                    f"Don't miss it — apply now! 🎯"
                ),
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("🚀 Apply Now", url=opp.apply_link)
                ]]),
            )
        except Exception:
            pass
