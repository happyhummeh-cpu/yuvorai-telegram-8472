"""
Yuvorai — Peer Pods Handler
Lets students discover, join, and interact with focused communities.
"""

from __future__ import annotations

import logging

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from sqlalchemy import select, func

from database.db import get_session
from database.models import User, Pod, PodMembership, PremiumPlan
from services.analytics import track_event
from utils.helpers import require_onboarding

logger = logging.getLogger(__name__)

PLAN_ORDER = {PremiumPlan.FREE: 0, PremiumPlan.STARTER: 1, PremiumPlan.GROWTH: 2, PremiumPlan.ELITE: 3}


@require_onboarding
async def cmd_pods(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    tg_id = update.effective_user.id
    await track_event(tg_id, "cmd_pods")

    async with get_session() as session:
        user_res = await session.execute(select(User).where(User.telegram_id == tg_id))
        user: User = user_res.scalar_one_or_none()

        pods_res = await session.execute(
            select(Pod).where(Pod.is_active == True).order_by(Pod.name)
        )
        pods = pods_res.scalars().all()

        # Get user's joined pods
        joined_res = await session.execute(
            select(PodMembership.pod_id).where(PodMembership.user_id == user.id)
        )
        joined_ids = {row[0] for row in joined_res.fetchall()}

    user_plan_rank = PLAN_ORDER.get(user.premium_plan, 0)

    text = "👥 *Yuvorai Peer Pods*\n_Join focused communities and grow together_\n\n"
    buttons = []

    for pod in pods:
        required_rank = PLAN_ORDER.get(pod.min_plan, 0)
        has_access    = user_plan_rank >= required_rank
        is_joined     = pod.id in joined_ids

        lock   = "" if has_access else f" 🔒 {pod.min_plan.value.capitalize()}"
        joined = " ✅" if is_joined else ""
        text  += f"{pod.emoji} *{pod.name}*{lock}{joined}\n_{pod.description}_\n\n"

        if has_access:
            label = "✅ Joined" if is_joined else f"Join {pod.emoji}"
            cb    = f"pod_leave_{pod.id}" if is_joined else f"pod_join_{pod.id}"
        else:
            label = f"🔒 Upgrade to {pod.min_plan.value.capitalize()}"
            cb    = "pod_upgrade"

        buttons.append([InlineKeyboardButton(label, callback_data=cb)])

    buttons.append([InlineKeyboardButton("💎 View Plans", callback_data="pod_upgrade")])
    await update.message.reply_text(text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(buttons))


async def handle_pods_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    tg_id = update.effective_user.id
    data  = query.data

    if data == "pod_upgrade":
        await query.message.reply_text(
            "💎 Upgrade your plan to unlock premium pods!\nSend /premium to see plans.",
        )
        return

    if data.startswith("pod_join_"):
        pod_id = int(data.split("_")[-1])
        async with get_session() as session:
            user_res = await session.execute(select(User).where(User.telegram_id == tg_id))
            user = user_res.scalar_one()
            pod_res  = await session.execute(select(Pod).where(Pod.id == pod_id))
            pod      = pod_res.scalar_one_or_none()

            if not pod:
                await query.answer("Pod not found.", show_alert=True)
                return

            # Check plan access
            if PLAN_ORDER.get(user.premium_plan, 0) < PLAN_ORDER.get(pod.min_plan, 0):
                await query.answer(
                    f"🔒 This pod requires {pod.min_plan.value.capitalize()} plan.", show_alert=True
                )
                return

            existing = await session.execute(
                select(PodMembership).where(
                    PodMembership.user_id == user.id,
                    PodMembership.pod_id  == pod_id,
                )
            )
            if not existing.scalar_one_or_none():
                session.add(PodMembership(user_id=user.id, pod_id=pod_id))
                pod.member_count = (pod.member_count or 0) + 1

        await track_event(tg_id, "pod_joined", {"pod_id": pod_id})
        invite_text = f"\n\n🔗 [Join the Telegram group]({pod.telegram_invite_link})" if pod.telegram_invite_link else ""
        await query.message.reply_text(
            f"🎉 You joined *{pod.name}*!{invite_text}\n\n"
            "Welcome to the community. Stay consistent, support others, and grow together! 💪",
            parse_mode="Markdown",
        )

    elif data.startswith("pod_leave_"):
        pod_id = int(data.split("_")[-1])
        async with get_session() as session:
            user_res = await session.execute(select(User).where(User.telegram_id == tg_id))
            user = user_res.scalar_one()
            membership = await session.execute(
                select(PodMembership).where(
                    PodMembership.user_id == user.id,
                    PodMembership.pod_id  == pod_id,
                )
            )
            m = membership.scalar_one_or_none()
            if m:
                await session.delete(m)
                # Decrement count
                pod_res = await session.execute(select(Pod).where(Pod.id == pod_id))
                pod = pod_res.scalar_one_or_none()
                if pod and pod.member_count > 0:
                    pod.member_count -= 1

        await query.answer("You've left the pod.", show_alert=True)
