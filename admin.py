"""
Yuvorai — Admin Handler
Full admin panel: add opportunities, broadcast, manage users, view analytics.
"""

from __future__ import annotations

import logging
from datetime import date, datetime

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from sqlalchemy import select, func

from database.db import get_session
from database.models import (
    User, Opportunity, Pod, PremiumPlan,
    OpportunityType, DifficultyLevel, SkillLevel, AnalyticsEvent,
)
from services.ai_engine import classify_opportunity
from services.analytics import track_event
from config import settings

logger = logging.getLogger(__name__)

# Admin state storage (in-memory for simplicity)
_admin_state: dict[int, dict] = {}


def is_admin(tg_id: int) -> bool:
    return tg_id in settings.ADMIN_TELEGRAM_IDS


# ─────────────────────────────────────────────────────────────────────────────
# /admin  —  Admin Dashboard
# ─────────────────────────────────────────────────────────────────────────────

async def cmd_admin(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    tg_id = update.effective_user.id
    if not is_admin(tg_id):
        await update.message.reply_text("⛔ Unauthorised.")
        return

    async with get_session() as session:
        user_count  = (await session.execute(select(func.count(User.id)))).scalar()
        opp_count   = (await session.execute(select(func.count(Opportunity.id)))).scalar()
        active_users = (await session.execute(
            select(func.count(User.id)).where(User.is_active == True)
        )).scalar()
        premium_users = (await session.execute(
            select(func.count(User.id)).where(User.premium_plan != PremiumPlan.FREE)
        )).scalar()

    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Add Opportunity",   callback_data="adm_add_opp")],
        [InlineKeyboardButton("✅ Verify Pending",    callback_data="adm_verify_opps")],
        [InlineKeyboardButton("📢 Broadcast Message", callback_data="adm_broadcast")],
        [InlineKeyboardButton("👥 Manage Users",      callback_data="adm_users")],
        [InlineKeyboardButton("📊 Analytics",         callback_data="adm_analytics")],
        [InlineKeyboardButton("🏘️ Manage Pods",       callback_data="adm_pods")],
    ])

    await update.message.reply_text(
        f"🛠 *Yuvorai Admin Panel*\n\n"
        f"📈 *Stats:*\n"
        f"• Total users: *{user_count}*\n"
        f"• Active users: *{active_users}*\n"
        f"• Premium users: *{premium_users}*\n"
        f"• Total opportunities: *{opp_count}*\n\n"
        "Choose an action 👇",
        parse_mode="Markdown",
        reply_markup=kb,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Admin Callbacks
# ─────────────────────────────────────────────────────────────────────────────

async def handle_admin_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    tg_id = update.effective_user.id

    if not is_admin(tg_id):
        await query.answer("⛔ Unauthorised", show_alert=True)
        return

    data = query.data

    # ── Add Opportunity ───────────────────────────────────────────────────
    if data == "adm_add_opp":
        _admin_state[tg_id] = {"action": "add_opp", "step": "title"}
        await query.message.reply_text(
            "➕ *Add New Opportunity*\n\nStep 1/6 — Send the *title* of the opportunity:",
            parse_mode="Markdown",
        )

    # ── Verify Pending ────────────────────────────────────────────────────
    elif data == "adm_verify_opps":
        async with get_session() as session:
            res = await session.execute(
                select(Opportunity).where(Opportunity.is_verified == False).limit(5)
            )
            pending = res.scalars().all()

        if not pending:
            await query.message.reply_text("✅ No pending opportunities to verify!")
            return

        for opp in pending:
            kb = InlineKeyboardMarkup([[
                InlineKeyboardButton("✅ Verify",  callback_data=f"adm_vfy_{opp.id}"),
                InlineKeyboardButton("🗑 Delete",  callback_data=f"adm_del_{opp.id}"),
            ]])
            await query.message.reply_text(
                f"*{opp.title}*\n{opp.summary[:200]}\n🔗 {opp.apply_link}",
                parse_mode="Markdown",
                reply_markup=kb,
            )

    elif data.startswith("adm_vfy_"):
        opp_id = int(data.split("_")[-1])
        async with get_session() as session:
            res = await session.execute(select(Opportunity).where(Opportunity.id == opp_id))
            opp = res.scalar_one_or_none()
            if opp:
                opp.is_verified = True
        await query.answer("✅ Opportunity verified!", show_alert=True)

    elif data.startswith("adm_del_"):
        opp_id = int(data.split("_")[-1])
        async with get_session() as session:
            res = await session.execute(select(Opportunity).where(Opportunity.id == opp_id))
            opp = res.scalar_one_or_none()
            if opp:
                opp.is_active = False
        await query.answer("🗑 Opportunity removed.", show_alert=True)

    # ── Broadcast ─────────────────────────────────────────────────────────
    elif data == "adm_broadcast":
        _admin_state[tg_id] = {"action": "broadcast"}
        await query.message.reply_text(
            "📢 *Broadcast Message*\n\nSend the message you want to broadcast to ALL active users.\n"
            "_Supports Markdown formatting._\n\nType your message now:",
            parse_mode="Markdown",
        )

    # ── Analytics ─────────────────────────────────────────────────────────
    elif data == "adm_analytics":
        await _show_analytics(query)

    # ── Users ─────────────────────────────────────────────────────────────
    elif data == "adm_users":
        await _show_users(query)

    # ── Pods ──────────────────────────────────────────────────────────────
    elif data == "adm_pods":
        async with get_session() as session:
            res = await session.execute(select(Pod))
            pods = res.scalars().all()

        text = "🏘️ *Pods Overview*\n\n"
        for pod in pods:
            text += f"{pod.emoji} {pod.name} — {pod.member_count} members\n"
        await query.message.reply_text(text, parse_mode="Markdown")


# ─────────────────────────────────────────────────────────────────────────────
# Admin free-text handler (multi-step flows)
# ─────────────────────────────────────────────────────────────────────────────

async def handle_admin_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    tg_id = update.effective_user.id
    if not is_admin(tg_id) or tg_id not in _admin_state:
        return

    state  = _admin_state[tg_id]
    action = state.get("action")
    text   = update.message.text.strip()

    # ── Broadcast flow ────────────────────────────────────────────────────
    if action == "broadcast":
        async with get_session() as session:
            res = await session.execute(
                select(User.telegram_id).where(User.is_active == True, User.alerts_enabled == True)
            )
            tg_ids = [row[0] for row in res.fetchall()]

        sent = failed = 0
        for uid in tg_ids:
            try:
                await ctx.bot.send_message(uid, text, parse_mode="Markdown")
                sent += 1
            except Exception:
                failed += 1

        del _admin_state[tg_id]
        await update.message.reply_text(
            f"📢 Broadcast complete!\n✅ Sent: {sent}\n❌ Failed: {failed}"
        )

    # ── Add Opportunity flow ───────────────────────────────────────────────
    elif action == "add_opp":
        step = state.get("step")

        step_flow = {
            "title":       ("summary",      "Step 2/6 — Send a short *summary* (1–2 lines):"),
            "summary":     ("description",  "Step 3/6 — Send the full *description* (or type 'skip'):"),
            "description": ("apply_link",   "Step 4/6 — Send the *apply link* (URL):"),
            "apply_link":  ("deadline",     "Step 5/6 — Send the *deadline* (YYYY-MM-DD) or 'none':"),
            "deadline":    ("eligibility",  "Step 6/6 — Send *eligibility* criteria (or 'skip'):"),
        }

        state[step] = text if text.lower() != "skip" else None

        if step == "eligibility":
            # All data collected — AI classify + save
            await update.message.reply_text("🤖 AI is classifying the opportunity…")
            title       = state.get("title", "")
            description = state.get("description") or state.get("summary", "")
            ai_data     = await classify_opportunity(title, description)

            # Parse deadline
            raw_deadline = state.get("deadline")
            parsed_deadline = None
            if raw_deadline:
                try:
                    parsed_deadline = date.fromisoformat(raw_deadline)
                except ValueError:
                    pass

            async with get_session() as session:
                opp = Opportunity(
                    title               = state["title"],
                    summary             = state["summary"],
                    description         = state.get("description"),
                    apply_link          = state["apply_link"],
                    deadline            = parsed_deadline,
                    eligibility         = state.get("eligibility"),
                    type                = OpportunityType.OTHER,
                    difficulty          = DifficultyLevel(ai_data.get("difficulty", "intermediate")),
                    is_beginner_friendly= ai_data.get("is_beginner_friendly", False),
                    is_low_competition  = ai_data.get("is_low_competition", False),
                    is_verified         = not ai_data.get("is_scam", False),
                    tags                = ai_data.get("tags", []),
                    added_by            = tg_id,
                )
                session.add(opp)

            del _admin_state[tg_id]
            await update.message.reply_text(
                f"✅ Opportunity added!\n"
                f"🤖 AI Classification:\n"
                f"• Difficulty: {ai_data.get('difficulty')}\n"
                f"• Beginner Friendly: {ai_data.get('is_beginner_friendly')}\n"
                f"• Low Competition: {ai_data.get('is_low_competition')}\n"
                f"• Tags: {', '.join(ai_data.get('tags', []))}\n"
                f"• Scam detected: {ai_data.get('is_scam')}"
            )
        else:
            next_step, prompt = step_flow[step]
            state["step"] = next_step
            await update.message.reply_text(prompt, parse_mode="Markdown")


# ─────────────────────────────────────────────────────────────────────────────
# Helper sub-views
# ─────────────────────────────────────────────────────────────────────────────

async def _show_analytics(query) -> None:
    async with get_session() as session:
        total_users    = (await session.execute(select(func.count(User.id)))).scalar()
        premium_users  = (await session.execute(
            select(func.count(User.id)).where(User.premium_plan != PremiumPlan.FREE)
        )).scalar()
        total_events   = (await session.execute(select(func.count(AnalyticsEvent.id)))).scalar()

        # Top events
        top_events_res = await session.execute(
            select(AnalyticsEvent.event_name, func.count(AnalyticsEvent.id).label("cnt"))
            .group_by(AnalyticsEvent.event_name)
            .order_by(func.count().desc())
            .limit(5)
        )
        top_events = top_events_res.fetchall()

    top_text = "\n".join(f"  • {e[0]}: {e[1]}" for e in top_events)
    await query.message.reply_text(
        f"📊 *Analytics Dashboard*\n\n"
        f"👥 Total Users: *{total_users}*\n"
        f"💎 Premium Users: *{premium_users}*\n"
        f"🔢 Total Events Tracked: *{total_events}*\n\n"
        f"🔥 *Top Events:*\n{top_text}",
        parse_mode="Markdown",
    )


async def _show_users(query) -> None:
    async with get_session() as session:
        res = await session.execute(
            select(User).order_by(User.created_at.desc()).limit(10)
        )
        users = res.scalars().all()

    text = "👥 *Recent Users*\n\n"
    for u in users:
        plan_emoji = {"free": "🆓", "starter": "⚡", "growth": "🌱", "elite": "💎"}.get(u.premium_plan.value, "")
        text += f"{plan_emoji} *{u.name}* | {u.college} | Y{u.year} | {u.branch}\n"

    await query.message.reply_text(text, parse_mode="Markdown")
